# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that should survive iteration-to-iteration.

Stable heuristics (lessons learned):
- Before first edit: inspect likely solution file, inspect one failing verifier/test clue, run one minimal reproducer.
- Keep reads path-scoped and <=200 lines (use `sed`/`head`/`tail`/`cat` <= 200 lines; one scoped read/search per call; path-scoped `rg --max-count`).
- After any edit that passes public tests, run verifier and assert hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0.
- If violated, simplify model/reduce params before next edit.
- Never dump raw `run.log`, `transcript.jsonl`, full `jobs/...` trees, or full `artifacts/...` trees.
