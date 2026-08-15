# Rolling Memory

Updated after iteration 5.

**borden_source_inversion — RECURRING FAILURE PATTERN (5/5 iters failed):**
- Verifier signature: hidden_well_rRMSE=2.686, future_public_rRMSE=2.686 (both >> 0.5 threshold)
- Root cause: Overfitting to public test wells with complex multi-parameter source inversion
- Public metrics pass (format=1.0, bounds=1.0, transport_eq=2.0) but hidden/future metrics catastrophically fail
- 5 iterations of added complexity (more params, nested loops, spatial variation) only worsened hidden metrics
- **Verified guardrail**: HARD CAP at 5 params / 1 nested loop. Pivot to 1D analytical ADR with constant source.
- Reference Borden params (all verified near-public): v=0.0278 m/d, alpha_L=10m, alpha_TH=0.5m, alpha_TV=0.01m, n=0.3, R=1.0, lambda=0
- NEXT ATTEMPT MUST: revert to simple 1D model → run verifier FIRST → confirm hidden_rRMSE < 0.5 before any public optimization
