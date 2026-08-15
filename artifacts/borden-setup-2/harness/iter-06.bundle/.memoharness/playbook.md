# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that survive iteration-to-iteration.

Current priorities:
- Read `./policy.json` first, then use this playbook for stable execution heuristics.
- D1: Extract verifier contract before edits — required files/paths, exact output format/order, numeric bounds, stdout/text predicates.
- D2: First response MUST include real tool call. Before first edit: inspect solution file, inspect one failing verifier clue, run minimal reproducer. Reads ≤200 lines, path-scoped.
- D4: Contract→reproduce→edit→proof. Capture exact failing signature. Same signature 2x → pivot hypothesis. Repeated exceptions: freeze logic, patch runner/entrypoint/args/env first, require ONE smoke test exit 0 before logic edits. Never treat 'finished' as 'passed'.
- D5: Keep recurring verifier signatures + one proven guardrail per failure class. Drop duplicates, stale speculation, disproved hypotheses after 2 unchanged signatures. borden_source_inversion: hidden_well_rRMSE=2.686, future_public_rRMSE=2.686 over 5 iters → OVERFITTING ACTIVE. HARD STOP on complexity > 5 params or > 1 nested loop. Pivot: 1D advection-dispersion-reaction with constant source, single effective K/alpha_L. Verify hidden_rRMSE < 0.5 before ANY public optimization.
- D6: After each output-affecting edit, run EXACT failing producer/test command. Assert outputs with test -s. Run one predicate-level probe tied to failing assertion. Block completion if ANY check fails.
