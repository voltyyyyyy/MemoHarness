# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that should survive iteration-to-iteration.

Current priorities:
- Read `./policy.json` first, then use this playbook for stable execution heuristics.
- D1 strategy: Extract verifier contract before edits: required files/paths, exact output format/order, numeric bounds, stdout/text predicates.
- D2 strategy: First response includes real tool call. Before first edit: inspect solution file, inspect one failing verifier clue, run minimal reproducer. Reads ≤200 lines, path-scoped.
- D4 strategy: Contract→reproduce→edit→proof. Capture exact failing signature. Same signature 2x → pivot hypothesis class. Repeated exceptions (non-zero exit/unhandled): freeze logic, patch runner/entrypoint/args/env first, require ONE smoke test exit 0 before logic edits. Never treat 'finished' as 'passed'.
- D5 strategy: Keep recurring verifier signatures + one proven guardrail per failure class. Drop duplicates, stale speculation, disproved hypotheses after 2 unchanged signatures. **borden_source_inversion: hidden_well_rRMSE=2.686, future_public_rRMSE=2.686 over 5 iters → OVERFITTING GUARDRAIL ACTIVE. HARD CAPS: ≤5 params, ≤1 nested loop. PIVOT: 1D analytical ADR with constant source, single effective K/alpha_L. Verify hidden_rRMSE < 0.5 BEFORE any public optimization.**
- D6 strategy: After each output-affecting edit, run exact failing producer/test command, assert outputs with test -s, run one predicate-level probe tied to failing assertion. Block completion if any check fails.
