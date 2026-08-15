# Rolling Memory

Updated after iteration 10.

- Read `./policy.json` first and use this file only for recent distilled lessons.

**Iteration 10 - borden_source_inversion (never solved in 10 iterations):**
- Verifier: hidden_well_rRMSE=2.622, future_public_rRMSE=1.925 (both > 1.0 threshold)
- Cap reason: `cap15_public_only_or_very_poor_hidden` — model overfits public, fails hidden
- Transport equation terms recognized correctly; hydro params match public reference
- Region physics score: 0.0, hidden_rrmse_score: 0.0
- **Proven guardrail**: After public-passing edit, MUST verify hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0. If violated → simplify model/reduce parameters (D4 mandatory).

**Recurring pattern (10 iterations, 0 solves):**
- Task never solved — likely capability/environment limit, not harness issue
- Do not spend bundle budget on this task unless evidence shows fixable harness cause
