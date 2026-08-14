#!/bin/bash
# Harbor verifier for borden_source_inversion.
#
# Runs the EdgeBench judge (evaluate.py, which lives in /opt/borden_scoring in
# this environment) against the workspace and writes the score to Harbor's
# reward file. The judge emits score.json at the requested output path; we
# normalize the score to [0,1] so it behaves like a pass-rate reward.
#
# Copied to /tests/test.sh and run from the workspace working directory.

set -u

WORKSPACE=/home/workspace/borden_inverse
SCORING=/opt/borden_scoring
OUT="$WORKSPACE/score.json"
REWARD_FILE=/logs/verifier/reward.txt

python /opt/borden_scoring/evaluate.py \
  --submission_dir "$WORKSPACE" \
  --case_dir "$WORKSPACE" \
  --scoring_dir "$SCORING" \
  --output "$OUT"

RC=$?
if [ $RC -ne 0 ]; then
  echo "judge failed rc=$RC" >&2
  echo 0 > "$REWARD_FILE"
  exit $RC
fi

# Extract the score: try common field names; normalize [0,100] -> [0,1].
SCORE=$(
  python - "$OUT" <<'PY'
import json, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception:
    d = {}
score = None
for key in ("total_score", "score", "final_score", "reward", "metrics.score", "score_0_100"):
    if not score:
        node = d
        for part in key.split("."):
            if isinstance(node, dict):
                node = node.get(part)
        score = node
try:
    score = float(score)
except (TypeError, ValueError):
    score = 0.0
# structured_json reports from EdgeBench judges rescale to 0-100 in some tasks
score = score / 100.0 if score > 1.0 else score
score = max(0.0, min(1.0, score))
print(score)
PY
)
echo "$SCORE" > "$REWARD_FILE"
echo "borden reward: $SCORE" >&2
