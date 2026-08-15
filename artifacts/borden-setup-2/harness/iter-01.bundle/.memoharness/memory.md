# Rolling Memory

Updated after iteration 1.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- Keep only recurring failures and verified repair heuristics here.

Recent distilled patterns:
- [D4] Solution passes public tests but fails hidden tests (cap15_public_only_or_very_poor_hidden). After public tests pass, probe hidden performance (hidden_well_rRMSE, future_public_rRMSE). If hidden rRMSE > 0.5 or future_public_rRMSE > 0.5, simplify solution or add regularization.
  Evidence: borden_source_inversion

Guardrail:
- Never treat completion text as evidence; only verifier-facing command outputs count.
