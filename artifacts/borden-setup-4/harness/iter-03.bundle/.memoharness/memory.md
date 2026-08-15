# Rolling Memory

Updated after iteration 3.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- No stable distilled patterns are available yet.
- Record recurring verifier failures and verified repair heuristics here.

Lesson from iteration 3 (borden_source_inversion):
  Public tests passed but hidden_well_rRMSE=2.63 (>0.5 threshold).
  The agent must run the verifier immediately after public tests pass and if hidden_well_rRMSE>0.5, stop logic edits and consider regularization or simpler models.
