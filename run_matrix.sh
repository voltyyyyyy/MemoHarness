#!/usr/bin/env bash
# Run the 4 MemoHarness setups on the local borden dataset, 2 at a time
# (NVIDIA API is 40 RPM — see plan), with per-setup API logging proxies.
#
# Requirements (set in your shell before running):
#   export NVIDIA_API_KEY=nvapi-...
#   (ANTHROPIC_AUTH_TOKEN is set from NVIDIA_API_KEY automatically)
#
# Usage:
#   bash run_matrix.sh            # setups 1-4, batches (1,2) then (3,4)
#   bash run_matrix.sh 1 3        # only setups 1 and 3 (still batched by pairs)
#   bash run_matrix.sh --dry-run  # print the plan without running
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO"
# Make `harbor` (and the venv python) findable by the loop's subprocesses.
export PATH="$REPO/.venv/Scripts:$PATH"
VENV_PY="$REPO/.venv/Scripts/python"
PORT_BY_SETUP=(0 8088 8089 8090 8091)
# outer (controller) model per setup, synced into WSL codex config before each run
OUTER_MODEL_BY_SETUP=(0 "" "nvidia/nemotron-3-super-120b-a12b" "nvidia/nemotron-3-ultra-550b-a55b" "nvidia/nemotron-3-ultra-550b-a55b" "nvidia/nemotron-3-super-120b-a12b")
WALLCLOCK_BUDGET_SEC="${MATRIX_BUDGET_SEC:-57600}"   # 16h per setup (agents burn their 30-min budget; 8h only fits ~6 iters)
declare -A PROXY_PIDS

DRY_RUN=0
WANT=()
for a in "$@"; do
  case "$a" in
    --dry-run) DRY_RUN=1 ;;
    *) WANT+=("$a") ;;
  esac
done
[[ ${#WANT[@]} -eq 0 ]] && WANT=(1 2 3 4)

if [[ -z "${NVIDIA_API_KEY:-}" ]]; then
  echo "!! set NVIDIA_API_KEY=nvapi-... first"; exit 1
fi
# Windows console is cp1252; force UTF-8 so unicode prints (e.g. '→') don't crash.
export PYTHONIOENCODING=utf-8
# UTF-8 mode: fixes Popen text-pipe encoding (controller prompt -> codex stdin)
# and harbor's session-JSONL reads (trajectory telemetry).
export PYTHONUTF8=1
# Controller codex (WSL) always talks to this dedicated proxy port; the
# sandbox agents use the per-setup ports (8088-8091).
CONTROLLER_PORT=8092
export ANTHROPIC_AUTH_TOKEN="$NVIDIA_API_KEY"
# Codex CLI on this machine runs inside WSL (MemoHarness prefers WSL on
# Windows); propagate the key via WSLENV so the controller can reach the
# logging proxy. The proxy address inside WSL is the Windows host IP (the
# WSL default gateway) — set once by wsl-setup (see README).
export OPENAI_API_KEY="$NVIDIA_API_KEY"
export WSLENV="${WSLENV:+$WSLENV:}OPENAI_API_KEY"

mkdir -p logs/sweep logs/api

start_controller_proxy() {
  "$VENV_PY" monitoring/api_log_proxy.py --port "$CONTROLLER_PORT" --setup controller \
    > "logs/sweep/controller.proxy.log" 2>&1 &
  CONTROLLER_PROXY_PID=$!
  echo "   controller proxy on :$CONTROLLER_PORT (pid $CONTROLLER_PROXY_PID)"
}

stop_controller_proxy() {
  kill "${CONTROLLER_PROXY_PID:-}" 2>/dev/null || true
  wait "${CONTROLLER_PROXY_PID:-}" 2>/dev/null || true
}

start_proxy() {
  local n="$1"; local port="${PORT_BY_SETUP[$n]}"
  "$VENV_PY" monitoring/api_log_proxy.py --port "$port" --setup "setup-$n" \
    > "logs/sweep/setup-$n.proxy.log" 2>&1 &
  PROXY_PIDS[$n]=$!
  sleep 1
  echo "   proxy setup-$n on :$port (pid ${PROXY_PIDS[$n]})"
}

stop_proxy() {
  local n="$1"
  kill "${PROXY_PIDS[$n]:-}" 2>/dev/null || true
  wait "${PROXY_PIDS[$n]:-}" 2>/dev/null || true
}

run_one() {
  local n="$1"
  local cfg="setups/setup-$n/experiment.json"
  # sync the outer (controller) model into the WSL codex config
  local outer="${OUTER_MODEL_BY_SETUP[$n]}"
  if [[ -n "$outer" ]] && command -v wsl.exe >/dev/null 2>&1; then
    wsl bash -lc "sed -i 's|^model = .*|model = \"$outer\"|' ~/.codex/config.toml" 2>/dev/null || true
    echo "   WSL controller model -> $outer"
  fi
  echo ">> [$n] starting memoharness --config $cfg (budget ${WALLCLOCK_BUDGET_SEC}s)"
  if [[ $DRY_RUN -eq 1 ]]; then
    echo "   memoharness --config $cfg (via $VENV_PY -m memoharness.harbor.loop)"
    return
  fi
  timeout "$WALLCLOCK_BUDGET_SEC" \
    "$VENV_PY" -m memoharness.harbor.loop --config "$cfg" \
    > "logs/sweep/setup-$n.out" 2>&1
  echo "   [$n] exit=$? — tail:"; tail -4 "logs/sweep/setup-$n.out"
}

run_batch() {
  local -a nums=("$@")
  echo "=== batch: setups ${nums[*]} ==="
  start_controller_proxy
  local n
  for n in "${nums[@]}"; do start_proxy "$n"; done
  for n in "${nums[@]}"; do run_one "$n" & done
  wait
  for n in "${nums[@]}"; do stop_proxy "$n"; done
  stop_controller_proxy
  echo "   batch done; API traces:"; wc -l logs/api/setup-*.jsonl 2>/dev/null || true
}

# ---- build setups + bundle copies -----------------------------------------
if [[ $DRY_RUN -eq 0 ]]; then
  "$VENV_PY" setups/generate_setups.py || exit 1
fi

batch=()
for n in "${WANT[@]}"; do
  batch+=("$n")
  if [[ ${#batch[@]} -eq 2 ]]; then
    run_batch "${batch[@]}"
    batch=()
  fi
done
[[ ${#batch[@]} -gt 0 ]] && run_batch "${batch[@]}"

echo
echo "=== done. per-setup run logs ==="
ls -la logs/sweep/setup-*.out 2>/dev/null
echo "=== API trace sizes ==="
wc -l logs/api/setup-*.jsonl 2>/dev/null
