# Rolling Memory

Updated after iteration 4.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- No stable distilled patterns are available yet.
- Record recurring verifier failures and verified repair heuristics here.

## Lesson from iteration 4 (borden_source_inversion)
After any edit that passes public tests, you MUST run the verifier and assert:
  hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0
If violated, simplify model/reduce params before next edit.
Failure example: hidden_well_rRMSE=2.62, future_public_rRMSE=1.93 → cap15_public_only_or_very_poor_hidden.
