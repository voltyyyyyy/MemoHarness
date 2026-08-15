# Rolling Memory

Updated after iteration 2.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- Keep only recurring failures and verified repair heuristics here.

Recent distilled patterns:
- [D4] Solution passes public tests but fails hidden tests (cap15_public_only_or_very_poor_hidden). After public tests pass, run verifier to check hidden_well_rRMSE and future_public_rRMSE. If hidden rRMSE > 0.5, STOP logic edits - simplify solution or add regularization instead.
  Evidence: borden_source_inversion (hidden_well_rRMSE=2.62, future_public_rRMSE=1.93)
  Guardrail: Never treat completion text as evidence; only verifier-facing command outputs count.
