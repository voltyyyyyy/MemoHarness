# Rolling Memory

Updated after iteration 5.

Key distilled lesson:
- borden_source_inversion: 0/5 solved. Public tests pass but hidden_well_rRMSE=2.62 (severe overfitting).
- Verifier caps score at 7.012 (cap15_public_only_or_very_poor_hidden).
- Fix pattern: After public tests pass, MUST check hidden_well_rRMSE and future_public_rRMSE.
- If hidden rRMSE > 0.5: simplify model (fewer params, regularization, simpler hypothesis class).
- Do not iterate on logic edits if hidden metrics don't improve — pivot hypothesis class.
