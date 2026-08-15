# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that should survive iteration-to-iteration.

Current priorities:
- Read `./policy.json` first, then use this playbook for stable execution heuristics.
- D1 strategy: Extract verifier contract before edits: required files/paths, exact output format/order, numeric bounds, stdout/text predicates.
- D2 strategy: First response MUST include real tool call. Before first edit: inspect solution file, one failing verifier clue, run minimal reproducer. Reads ≤200 lines, path-scoped.
- D4 strategy: Contract→reproduce→edit→proof. Capture exact failing signature. Same signature 2x → pivot hypothesis. Repeated exceptions: freeze logic, patch runner/entrypoint/args/env first, require ONE smoke test exit 0 before logic edits. 'Finished' ≠ 'passed'.
- D5 strategy: borden_source_inversion: 7 iters, hidden_rRMSE=2.41, future_rRMSE=1.79 → OVERFITTING. Public tests passing is INSUFFICIENT. Run verifier FIRST. If hidden_rRMSE>0.5 OR future_rRMSE>0.5: STOP complex optimization. Hard caps: ≤5 params, ≤1 nested loop. Pivot: 1D analytical ADE, constant source, single K/alpha_L. Use published Borden reference. Verify BOTH <0.5 before ANY refinement.
- D6 strategy: After each output-affecting edit, run EXACT failing producer/test command. Assert outputs with test -s. Run one predicate-level probe tied to failing assertion. Block completion if ANY check fails.