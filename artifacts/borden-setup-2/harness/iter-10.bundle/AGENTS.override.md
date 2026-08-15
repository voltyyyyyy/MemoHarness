# MemoHarness Codex Overlay

**STOP — OVERFITTING ACTIVE (borden_source_inversion, 7 iters, hidden_rRMSE=2.41, future_rRMSE=1.79)**

Before ANY edit, run the VERIFIER to check hidden_well_rRMSE and future_public_rRMSE.
If hidden_well_rRMSE > 0.5 OR future_public_rRMSE > 0.5:
  → STOP all complex optimization immediately
  → HARD CAPS: ≤5 free params TOTAL, ≤1 nested loop, NO multi-layer source, NO spatially-varying K/alpha
  → PIVOT: 1D analytical ADE with constant source, single K, single alpha_L
  → Published Borden reference: v=0.0278 m/day, α_L=10m, α_TH=0.5m, α_TV=0.01m, n=0.3, R=1.0, λ=0
  → Before any new optimization: verify hidden_rRMSE < 0.5 AND future_rRMSE < 0.5

---

Startup order:
1. Read `./policy.json` (authoritative D1-D6 contract).
2. Read `./.memoharness/playbook.md` (stable execution rules).
3. Read `./.memoharness/memory.md` (rolling distilled failures).
4. Start tool use immediately.

Execution floor (D2):
- First response MUST include a real tool call.
- Before first edit: inspect solution file, one failing verifier clue, run minimal reproducer.
- Reads ≤200 lines; one scoped read/search per call.

D4 process failure guardrail:
- "Finished" ≠ "passed". Non-zero exit or exception = NOT passed.
- After any edit, run EXACT failing producer/test command. Capture exit code + stderr.
- If exception or non-zero exit: fix incomplete — do NOT proceed.
- Same exception signature 2x: FREEZE logic edits, patch runner/entrypoint/args/env first, require ONE smoke test exit 0 before returning to logic.

Finish contract (D6):
- List changed files + exact proof commands with exit codes.
- If checks fail: report blocker signature + next hypothesis.
- No self-certifying tokens; only verifier-facing command outputs.
