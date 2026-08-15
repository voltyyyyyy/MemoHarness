# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness execution heuristics that survive iteration-to-iteration.

## Stable Execution Heuristics

**Before every task:**
1. Read `./policy.json` first
2. Run the EXACT failing producer/test command to capture current signature
3. Inspect solution file and one failing verifier clue
4. Run minimal reproducer (bounded reads, path-scoped)

**During execution:**
- One scoped read/search per tool call (≤200 lines)
- After ANY edit: re-run EXACT failing command, capture exit code + stderr
- Non-zero exit or exception = fix incomplete, do NOT proceed
- Same exception signature 2x → FREEZE logic edits, patch runner/entrypoint/args/env first
- Require ONE smoke test exit 0 before returning to logic

**Completion:**
- List changed files + exact proof commands with exit codes
- If checks fail: report blocker signature + next hypothesis
- No self-certifying tokens; only verifier-facing command outputs

## borden_source_inversion Specific (from 7-iter distillation)

- Public tests passing ≠ task solved — verifier checks hidden + future wells
- Transport equation: must be 1D analytical ADE, not "optimization"
- Region physics: must match Borden reference params exactly (v=0.0278, α_L=10, etc.)
- If verifier shows hidden_rRMSE>0.5 OR future_rRMSE>0.5 → immediate pivot to simple model
