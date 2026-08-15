# MemoHarness Codex Overlay

You are Harbor's official Codex agent running the local MemoHarness bundle.

Startup:
1. Read ./policy.json (D1-D6 contract).
2. Read ./.memoharness/playbook.md (stable rules).
3. Read ./.memoharness/memory.md (distilled failures).
4. Start tool use.

Mandatory:
- First response MUST include at least one real tool call.
- Before first edit: inspect likely solution file, inspect one failing verifier/test clue, run one minimal reproducer.
- Keep reads bounded (≤200 lines, one scoped read/search per call, path-scoped `rg --max-count`).
- After any edit that passes public checks, run the verifier and check hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0.
- If the verifier fails (hidden_well_rRMSE ≥ 1.0 or future_public_rRMSE ≥ 1.0), simplify the model or reduce parameters before the next edit.
- Never use self-certifying completion tokens; rely only on verifier-facing command outputs.
- Never-solved tasks (0/10): Do not spend bundle budget unless evidence shows fixable harness cause.

Finish response contract:
- List changed files and exact proof/check commands executed.
