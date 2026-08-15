#!/usr/bin/env bash
# Clean setup-4 round-2 launch: archive round-1 state, reset harness/bank,
# start throttled proxies, verify watcher, launch solo loop.
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
export PATH="$REPO/.venv/Scripts:$PATH"
export VENV_PY="$REPO/.venv/Scripts/python"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
export NVIDIA_API_KEY="${NVIDIA_API_KEY:?set NVIDIA_API_KEY first}"
export ANTHROPIC_AUTH_TOKEN="$NVIDIA_API_KEY" OPENAI_API_KEY="$NVIDIA_API_KEY"

# 1) archive round-1 (keep everything for the audit)
stamp=$(date +%Y%m%d-%H%M)
for d in "artifacts/borden-setup-4" "jobs/borden-setup-4"; do
  [ -d "$d" ] && mv "$d" "${d}-round1-${stamp}"
done
for f in "logs/api/setup-4.jsonl" "logs/sweep/setup-4.out"; do
  [ -f "$f" ] && mv "$f" "${f%.*}-round1-${stamp}.${f##*.}"
done

# 2) reset harness to the base initial bundle
rm -rf setups/setup-4/harness_codex
cp -r configs/harness_codex setups/setup-4/harness_codex

# 3) start throttled proxies (one listener each — purge first)
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { \$_.CommandLine -match 'api_log_proxy' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -ErrorAction SilentlyContinue }" 2>/dev/null
sleep 3
nohup "$VENV_PY" monitoring/api_log_proxy.py --port 8091 --setup setup-4 \
  --log-dir logs/api --rate-limit 2 --burst 1 > logs/sweep/setup-4.proxy.log 2>&1 &
nohup "$VENV_PY" monitoring/api_log_proxy.py --port 8092 --setup controller \
  --log-dir logs/api --rate-limit 1 --burst 1 > logs/sweep/controller.proxy.log 2>&1 &
sleep 4
echo "proxies:"
netstat -ano | grep -E ":809[12]" | grep LISTEN

# 4) watcher (fresh) + verify it flips setup-4 -> super
nohup bash scripts/controller_model_watcher.sh > logs/sweep/watcher.out 2>&1 &
sleep 12
echo "watcher log:"; tail -2 logs/sweep/watcher.out

# 5) launch solo loop (fresh bank -> iteration 1)
nohup timeout 57600 "$VENV_PY" -m memoharness.harbor.loop \
  --config setups/setup-4/experiment.json --iterations 10 \
  > logs/sweep/setup-4.out 2>&1 &
echo "setup-4 round-2 launched (pid $!)"
