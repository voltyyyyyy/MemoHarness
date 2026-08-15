# Rolling Memory

Updated after iteration 6.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- After any edit that passes public tests, run the verifier and check hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0.
- If violated, simplify the model or reduce parameters before the next edit.
- If the same verifier signature (high hidden_well_rRMSE and future_public_rRMSE) repeats twice, pivot hypothesis class.
- Keep memory to recurring verifier signatures plus one proven guardrail per failure class. Drop duplicates, stale speculation, and disproved hypotheses after two unchanged signatures.
