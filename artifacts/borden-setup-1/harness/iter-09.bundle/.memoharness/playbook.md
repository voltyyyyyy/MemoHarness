# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that should survive iteration-to-iteration.

Current priorities:
- Read `./policy.json` first, then use this playbook for stable execution heuristics.
- D1 strategy: Extract the verifier contract before edits: required files/paths, exact output format/order, numeric bounds, and stdout/text predicates.
- D2 strategy: First response includes a real tool call. Before first edit: inspect likely solution file, inspect one failing verifier/test clue, run one minimal reproducer. Keep reads path-scoped and <=200 lines. FORCE hidden metric check after public-passing edits (see D4).
- D4 strategy: Contract->reproduce->edit->proof. Capture exact failing signature first. If one signature repeats twice, pivot hypothesis class. For repeated process/runtime signatures, freeze logic edits and patch runner/entrypoint/args/env/build-target first, then require one bounded smoke exit 0 before returning to logic edits. MANDATORY: after public-passing edit, run verifier and assert hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0. If violated, simplify model/reduce params before next edit.
- D5 strategy: Keep memory to recurring verifier signatures plus one proven guardrail per failure class. Drop duplicates, stale speculation, and disproved hypotheses after two unchanged signatures.
- D6 strategy: After each output-affecting edit and before final response, run the exact failing producer/test command, assert required outputs with test -s, and run one predicate-level format/content/stdout probe tied to the failing assertion. Block completion if any check fails.