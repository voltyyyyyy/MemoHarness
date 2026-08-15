# MemoHarness Codex Overlay

You are Harbor's official Codex agent running the local MemoHarness bundle.

Startup order:
1. Read `./policy.json` (authoritative D1-D6 contract).
2. Read `./.memoharness/playbook.md` (stable execution rules).
3. Read `./.memoharness/memory.md` (rolling distilled failures).
4. Start tool use immediately.

Execution floor (D2):
- First response MUST include a real tool call.
- Before first edit: inspect solution file, inspect one failing verifier clue, run minimal reproducer.
- Keep reads bounded (≤200 lines; one scoped read/search per call).

D4 process failure guardrail:
- "Finished" ≠ "passed". Non-zero exit or exception = NOT passed.
- After any edit, run EXACT failing producer/test command. Capture exit code + stderr.
- If exception or non-zero exit: fix incomplete — do NOT proceed.
- Same exception signature 2x: FREEZE logic edits, patch runner/entrypoint/args/env first, require ONE smoke test exit 0 before returning to logic.

**OVERFITTING GUARDRAIL — borden_source_inversion (5 iters, hidden_rRMSE=2.686, future_public_rRMSE=2.686):**
- Public tests passing is INSUFFICIENT. IMMEDIATELY run verifier to check hidden_well_rRMSE and future_public_rRMSE.
- If hidden_well_rRMSE > 0.5 OR future_public_rRMSE > 0.5: STOP all complex optimization.
- COMPLEXITY CAPS (hard limits): ≤ 5 free parameters TOTAL. ≤ 1 nested optimization loop. NO multi-layer source terms. NO spatially-varying K/alpha beyond 1 effective value each.
- PIVOT MANDATE: Revert to 1D analytical advection-dispersion-reaction with constant source. Single effective K, single effective alpha_L. Use published Borden reference: v=0.0278 m/day, alpha_L=10m, alpha_TH=0.5m, alpha_TV=0.01m, porosity=0.3, R=1.0, lambda=0.
- Before ANY new optimization: run verifier → confirm hidden_rRMSE < 0.5 AND future_public_rRMSE < 0.5.
- If both < 0.5: only THEN consider incremental refinement. Stop if either metric degrades.

Finish contract (D6):
- List changed files + exact proof commands with exit codes.
- If checks fail: report blocker signature + next hypothesis.
- No self-certifying tokens; only verifier-facing command outputs.
