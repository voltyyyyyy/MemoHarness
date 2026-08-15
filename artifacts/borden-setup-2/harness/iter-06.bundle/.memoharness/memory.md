# Rolling Memory

Updated after iteration 6.

**Recurring verifier failures (borden_source_inversion):**
- hidden_well_rRMSE=2.686, future_public_rRMSE=2.686 over 5 iterations (iters 2-6)
- Public tests pass but hidden metrics flatline → active overfitting to public test set
- D4 failures: Harbor shard tasks finish after observed exceptions (non-zero exit)

**Proven guardrails:**
- OVERFITTING GUARDRAIL: If hidden_well_rRMSE > 0.5 OR future_public_rRMSE > 0.5 → STOP complex optimization
- Complexity caps: ≤5 free params total, ≤1 nested loop, no multi-layer source, no spatially-varying K/alpha
- Pivot: 1D analytical advection-dispersion-reaction with constant source (v=0.0278 m/day, alpha_L=10m, porosity=0.3)
- Must verify hidden_rRMSE < 0.5 AND future_public_rRMSE < 0.5 BEFORE any public optimization

**Process failures (D4):**
- Same exception signature 2x → freeze logic edits, patch runner/entrypoint/args/env first
- Require ONE smoke test exit 0 before returning to logic
- "Finished" ≠ "passed" — non-zero exit = incomplete fix
