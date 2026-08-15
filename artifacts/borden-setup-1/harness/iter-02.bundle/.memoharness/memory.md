# Rolling Memory

Updated after iteration 2.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- **borden_source_inversion (iter 2): PUBLIC PASS / HIDDEN FAIL** — score=7.012, cap15_public_only_or_very_poor_hidden
  - hidden_well_rRMSE=2.62, future_public_rRMSE=1.93 (both >> 1.0 threshold)
  - region_physics_score=0.0, hidden_rrmse_score=0.0
  - Transport equation terms recognized, hydro params match public reference
  - **Root cause**: Overfit to public tests. Solution complexity too high for generalization.
  - **Guardrail**: After ANY public-passing edit, MUST run verifier and check hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0. If violated → simplify (reduce params, add regularization, or switch hypothesis class) before next edit.
- No other stable distilled patterns available yet.
- Record recurring verifier failures and verified repair heuristics here.
