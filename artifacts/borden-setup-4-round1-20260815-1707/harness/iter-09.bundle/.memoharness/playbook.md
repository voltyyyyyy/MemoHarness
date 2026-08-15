# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that should survive iteration-to-iteration.

Current priorities:
- Read `./policy.json` first, then use this playbook for stable execution heuristics.
- D1 strategy: Extract the verifier contract before edits: required files/paths, exact output format/order, numeric bounds, and stdout/text predicates.
- D2 strategy: First response includes a real tool call. Before first edit: inspect likely solution file, inspect one failing verifier/test clue, run one minimal reproducer. Keep reads path-scoped and <=200 lines.
- D4 strategy: Contract->reproduce->edit->proof. Capture exact failing signature first. If signature repeats twice, pivot hypothesis class. For repeated process/runtime signatures: freeze logic edits, patch runner/entrypoint/args/env/build-target first, require bounded smoke exit 0 before resuming logic edits. EXCEPTION GUARD: On ANY exception during reproduction or edit, halt loop immediately. Run ONE bounded smoke test exercising patched path. Only resume logic edits after clean exit 0.
- D5 strategy: Keep memory to recurring verifier signatures plus one proven guardrail per failure class. Drop duplicates, stale speculation, and disproved hypotheses after two unchanged signatures.
- D6 strategy: After each output-affecting edit and before final response, run the exact failing producer/test command, assert required outputs with test -s, and run one predicate-level format/content/stdout probe tied to the failing assertion. Block completion if any check fails.

Distilled emphasis:
- Recent distilled pressure is highest on D4 (1 pattern(s)); keep that dimension under active scrutiny.