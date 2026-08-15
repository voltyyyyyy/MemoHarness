# Rolling Memory

Updated after iteration 7.

**Distilled Failure Pattern (borden_source_inversion):**
- 7 iterations, ALL failed: hidden_well_rRMSE ≈ 2.4–2.7, future_public_rRMSE ≈ 1.8–2.7
- Public tests pass but verifier caps score at ~7.15 (cap_reason: cap15_public_only_or_very_poor_hidden)
- Every iteration: agent claims "Finished" but verifier rejects — "Finished" ≠ "passed"
- Root cause: Overfitting to public test wells with complex multi-parameter models (>10 params, multiple nested loops, spatially-varying K/alpha)
- Transport equation terms recognized correctly, but numerical approach describes "optimization" not "1D analytical ADE"
- Region physics score = 0.0 consistently — wrong conceptual model

**Verified Guardrail:**
- Before ANY optimization: run verifier, check hidden_rRMSE < 0.5 AND future_rRMSE < 0.5
- If either > 0.5: HARD STOP — revert to 1D analytical ADE with constant source, single K, single alpha_L
- Published Borden reference params: v=0.0278, α_L=10, α_TH=0.5, α_TV=0.01, n=0.3, R=1.0, λ=0
- Complexity caps: ≤5 free parameters TOTAL, ≤1 nested optimization loop

**What to drop (disproved):**
- Multi-layer source terms
- Spatially-varying K/alpha beyond 1 effective value each
- Any model with >5 free parameters
