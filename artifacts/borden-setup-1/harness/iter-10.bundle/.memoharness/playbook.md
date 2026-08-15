# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that should survive iteration-to-iteration.

Current priorities:
- Read `./policy.json` first, then use this playbook for stable execution heuristics.
- D1: Extract verifier contract before edits.
- D2: First response = tool call. Before edit: inspect solution file, failing clue, minimal reproducer. Bounded reads.
- D4: Contract→reproduce→edit→proof. Signature repeats 2x → pivot. Runtime repeats → freeze logic, patch runner first, require smoke exit 0. MANDATORY: after public pass, verify hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0.
- D5: Keep recurring signatures + 1 guardrail per class. Drop duplicates/stale/disproved after 2 unchanged signatures.
- D6: After each output-affecting edit: run exact failing command, assert outputs, run predicate probe. Block if any check fails.
