#!/usr/bin/env bash
# Watch the sweep logs and keep the WSL codex config model synced to the
# setup whose controller call is starting. Shared config.toml can only hold
# one model; per-setup controller calls must flip it before codex starts.
# Setup -> outer model:
#   setup-1: nemotron-3-super-120b-a12b   setup-2: nemotron-3-ultra-550b-a55b
#   setup-3: nemotron-3-ultra-550b-a55b   setup-4: nemotron-3-super-120b-a12b
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
declare -A MODEL_BY_SETUP=(
  [1]="nvidia/nemotron-3-super-120b-a12b"
  [2]="nvidia/nemotron-3-ultra-550b-a55b"
  [3]="nvidia/nemotron-3-ultra-550b-a55b"
  [4]="nvidia/nemotron-3-super-120b-a12b"
)
declare -A SEEN=([1]=0 [2]=0 [3]=0 [4]=0)
sync_model() {
  local n="$1"
  local m="${MODEL_BY_SETUP[$n]}"
  wsl bash -lc "sed -i 's|^model = .*|model = \"$m\"|' ~/.codex/config.toml" 2>/dev/null
  echo "$(date +%H:%M:%S) watcher: setup-$n controller call -> model $m"
}
while true; do
  for n in 1 2 3 4; do
    f="$REPO/logs/sweep/setup-$n.out"
    [ -f "$f" ] || continue
    c=$(grep -c "Controller call-00. started" "$f" 2>/dev/null || true)
    if [ "$c" -gt "${SEEN[$n]}" ]; then
      SEEN[$n]="$c"
      sync_model "$n"
    fi
  done
  sleep 10
done
