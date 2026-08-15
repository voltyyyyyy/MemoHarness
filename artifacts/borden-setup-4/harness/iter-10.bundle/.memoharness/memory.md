# Rolling Memory

Updated after iteration 10.

- Recurring verifier signature: cap15_public_only_or_very_poor_hidden (public tests pass, hidden_well_rRMSE > 0.5).
- Proven guardrail: After public tests pass, run the verifier to check hidden_well_rRMSE and future_public_rRMSE.
  If hidden_well_rRMSE > 0.5, stop logic edits, simplify the solution or add regularization, and then re-run the verifier.
  Do not claim completion until hidden_well_rRMSE < 0.5.
