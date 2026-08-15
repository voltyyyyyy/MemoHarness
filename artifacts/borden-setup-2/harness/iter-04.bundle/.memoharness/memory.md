# Rolling Memory (Iteration 4)

## Recurring Verifier Failures
**borden_source_inversion** (4/4 failed, primary D4):
- hidden_well_rRMSE: 2.63 (threshold 0.5) — massive overfitting
- future_public_rRMSE: 1.93 (threshold 0.5) — massive overfitting
- Score capped at 7.007 by `cap15_public_only_or_very_poor_hidden`
- 95 tool calls, no config delta, no working solution

## Proven Guardrails
1. **Overfitting pivot**: After public pass, if hidden_well_rRMSE > 0.5 OR future_public_rRMSE > 0.5 → STOP complex optimization, pivot to basic advection-dispersion-reaction + simple source
2. **Complexity cap**: > 10 free params or > 2 nested optimization loops → reduce complexity
3. **D4 exception freeze**: Same exception signature 2x → freeze logic, patch runner/entrypoint/args/env, require ONE smoke test exit 0

## Disproved Hypotheses (drop)
- Multi-parameter optimization fits public but fails hidden
- Complex source inversion with many degrees of freedom
- Iterative numerical solvers without regularization
