# Rolling Memory

Updated after iteration 3.

- Failure: borden_source_inversion, score=7.0, cap_reason=cap15_public_only_or_very_poor_hidden, hidden_well_rRMSE=2.62, future_public_rRMSE=1.93.
- Lesson: Public tests passing but hidden metrics poor indicates overfitting. Must simplify hypothesis class and check hidden metrics after any public-passing edit.
- Guardrail: If hidden_well_rRMSE > 1.0 or future_public_rRMSE > 1.0 after an edit, reduce model complexity before next edit.
