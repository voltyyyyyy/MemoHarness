# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that should survive iteration-to-iteration.

Current priorities:
- Read `./policy.json` first, then use this playbook for stable execution heuristics.
- D1 strategy: Extract the verifier contract before edits: required files/paths, exact output format/order, numeric bounds, and stdout/text predicates.
- D2 strategy: First response includes a real tool call. Before first edit: inspect likely solution file, inspect one failing verifier/test clue, run one minimal reproducer. Keep reads path-scoped and <=200 lines.
- D4 strategy: Contract->reproduce->edit->proof. Capture exact failing signature first. If one signature repeats twice, pivot hypothesis class. For repeated process/runtime exceptions (non-zero exit, unhandled exception): freeze logic edits, patch runner/entrypoint/args/env/build-target first, then require ONE bounded smoke test exit 0 before returning to logic edits. Never treat 'finished' as 'passed'.
- D5 strategy: Keep memory to recurring verifier signatures plus one proven guardrail per failure class. Drop duplicates, stale speculation, and disproved hypotheses after two unchanged signatures.
- D6 strategy: After each output-affecting edit and before final response, run the exact failing producer/test command, assert required outputs with test -s, and run one predicate-level format/content/stdout probe tied to the failing assertion. Block completion if any check fails.

Stable failure-class guardrails (from iter 1-3):
- **Overfitting to public tests** (borden_source_inversion): After public pass, MANDATORY verifier check for hidden_well_rRMSE and future_public_rRMSE. Threshold: both < 0.5. If exceeded: simplify model (reduce params < 10, remove nested optimization), pivot to simple physical model (advection-dispersion-reaction with basic source). Complex fitting = hidden failure.
- **Process exceptions** (D4): Same signature 2x → freeze logic, patch runner/entrypoint/env first, smoke test exit 0 required before logic edits resume.
