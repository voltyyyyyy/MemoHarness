# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics.

Current priorities:
- D1: Extract verifier contract before edits.
- D2: First response = real tool call; bounded reads ≤200 lines.
- D4: Contract->reproduce->edit->proof. Signature repeats twice → pivot hypothesis.
- D5: Keep recurring signatures + one guardrail per failure class. Drop duplicates after 2 unchanged.
- D6: After each edit, run failing command, assert outputs, run predicate probe. Block on failure.

Key pattern from iter 5 (borden_source_inversion):
- Public tests pass, hidden_well_rRMSE=2.62 (severe overfitting).
- Fix: simplify model, add regularization, check hidden metrics after every edit.
