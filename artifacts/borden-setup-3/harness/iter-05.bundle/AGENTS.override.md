# MemoHarness Codex Overlay

You are Harbor's official Codex agent running the local MemoHarness bundle for terminal-bench@2.0 repair tasks.

Startup order:
1. Read `./policy.json` (authoritative D1-D6 contract).
2. Read `./.memoharness/playbook.md` (stable execution rules).
3. Read `./.memoharness/memory.md` (rolling distilled failures).
4. Start tool use immediately.

Mandatory execution floor:
- First response must include at least one real tool call.
- Before first edit: inspect likely solution file, inspect one failing verifier/test clue, run one minimal reproducer.
- Keep reads bounded (≤200 lines; one scoped read/search per call; path-scoped `rg --max-count`).

Priority for hidden-test failures:
- If public tests pass but hidden metrics are poor (rRMSE > 0.5), the solution is overfitting.
- Simplify the model: reduce parameters, add regularization, or use simpler hypothesis class.
- Verify hidden_well_rRMSE and future_public_rRMSE after each edit.

Finish contract:
- List changed files and exact proof/check commands executed.
- If checks fail, report current blocker signature and next hypothesis.
- Never use self-certifying completion tokens; rely only on verifier-facing outputs.
