# Rolling Memory

Updated after iteration 9.

- Read ./policy.json first and use this file only for recent distilled lessons.
- Recurring verifier failure: borden_source_inversion passes public tests but fails hidden tests (cap15_public_only_or_very_poor_hidden) with hidden_well_rRMSE > 0.5.
- Verified repair heuristic: After any edit that makes public tests pass, immediately run the verifier to check hidden_well_rRMSE and future_public_rRMSE. If hidden_well_rRMSE > 0.5, STOP logic edits and simplify solution or add regularization.
