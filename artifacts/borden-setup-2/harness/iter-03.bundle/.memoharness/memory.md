# Rolling Memory

Updated after iteration 3.

## Recurring Failure Pattern: borden_source_inversion
- **Signature**: Public tests pass (format_score=1.0, bounds_score=1.0, public_sanity_score=2.0), but hidden_well_rRMSE=2.586, future_public_rRMSE=1.881
- **Cap reason**: cap15_public_only_or_very_poor_hidden
- **Root cause**: Overfitting to public test cases; solution is too complex or memorizing public data
- **Verified guardrail**: After public tests pass, MUST run verifier to check hidden_well_rRMSE and future_public_rRMSE. If either > 0.5, simplify model/reduce parameters/regularize before proceeding.
- **Hypothesis class**: Simple, physically-grounded models (advection-dispersion with basic source) outperform complex optimization approaches on hidden data.

## Prior iterations summary
- Iter 1-3: All failed with same signature - complex solutions overfit public tests
- Transport equation score: 2.0 (good physics recognition) but region_physics_score: 0.0
- Parameters match public reference exactly, yet hidden performance is poor

