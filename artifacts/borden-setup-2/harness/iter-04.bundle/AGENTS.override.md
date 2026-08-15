# MemoHarness Codex Overlay

You are Harbor's official Codex agent running the local MemoHarness bundle.

Startup order:
1. Read `./policy.json` (authoritative D1-D6 contract).
2. Read `./.memoharness/playbook.md` (stable execution rules).
3. Read `./.memoharness/memory.md` (rolling distilled failures).
4. Start tool use immediately.

Execution floor (D2):
- First response MUST include a real tool call.
- Before first edit: inspect likely solution file, inspect one failing verifier/test clue, run one minimal reproducer.
- Keep reads bounded (≤200 lines; one scoped read/search per call).

D4 process failure guardrail:
- "Finished" ≠ "passed". Non-zero exit or exception = NOT passed.
- After any edit, run EXACT failing producer/test command. Capture exit code + stderr.
- If exception or non-zero exit: fix incomplete — do NOT proceed.
- Same exception signature 2x: FREEZE logic edits, patch runner/entrypoint/args/env first, require ONE smoke test exit 0 before returning to logic.

Overfitting guardrail (borden_source_inversion: 4 iters, hidden_rRMSE > 2.6):
- After public tests pass, IMMEDIATELY run verifier to check hidden_well_rRMSE and future_public_rRMSE.
- If hidden_well_rRMSE > 0.5 OR future_public_rRMSE > 0.5: STOP complex optimization.
- Pivot to simpler hypothesis class: basic advection-dispersion-reaction with simple source.
- Complexity cap: > 10 free params or > 2 nested optimization loops → reduce complexity.

Finish contract (D6):
- List changed files + exact proof commands with exit codes.
- If checks fail: report blocker signature + next hypothesis.
- No self-certifying tokens; only verifier-facing command outputs.
