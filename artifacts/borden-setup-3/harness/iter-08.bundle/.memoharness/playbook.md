# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that should survive iteration-to-iteration.

Current priorities:
- Read `./policy.json` first, then use this playbook for stable execution heuristics.
- D1 strategy: Extract verifier contract: required files/paths, exact output format/order, numeric bounds, stdout/text predicates.
- D2 strategy: First response includes real tool call. Before first edit: inspect solution file, one failing verifier clue, run minimal reproducer. Bounded reads ≤200 lines.
- D4 strategy: Contract->reproduce->edit->proof. Capture exact failing signature. If signature repeats twice, pivot hypothesis class (switch_strategy). For runtime signatures, freeze logic edits and patch runner/entrypoint/args/env first; require bounded smoke exit 0. Stop only when reward ≥ 0.5.
- D5 strategy: Keep recurring verifier signatures + one proven guardrail per failure class. Drop duplicates, stale speculation, disproved hypotheses after two unchanged signatures. Enforce D4 pivot_after guardrail.
- D6 strategy: After each output-affecting edit, run exact failing producer/test command, assert outputs with test -s, run one predicate-level probe. Validate reward ≥ 0.5, not just verifier pass. Block if any check fails.

Distilled emphasis:
- Recent distilled pressure is highest on D4 (2 pattern(s)); keep that dimension under active scrutiny.
- Recent distilled pressure is highest on D6 (2 pattern(s)); keep that dimension under active scrutiny.
- Recent distilled pressure is highest on D5 (1 pattern(s)); keep that dimension under active scrutiny.