# Rolling Memory

Updated after iteration 5.

## Distilled Lessons (iterations 1-5)

**borden_source_inversion** - NEVER SOLVED (0/5):
- Verifier signature: hidden_well_rRMSE ~2.62, future_public_rRMSE ~1.93 (both >> 1.0 threshold)
- Cap reason: cap15_public_only_or_very_poor_hidden
- Transport equation parameters match public reference (velocity, dispersivities, porosity, retardation, lambda)
- But region_physics_score = 0.0 - hidden/future physics validation failing
- Lesson: Model complexity is too high; overfitting to public data. Must simplify/reduce params when hidden metrics > 1.0.

**Recurring Verifier Contract (D1):**
- Required: hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0 (MANDATORY gate)
- Output format: exact file paths, numeric bounds, stdout/text predicates
- Score components: format(1), bounds(1), public_sanity(2), method_workflow(1), transport_eq(2), region_physics(?)

**Proven Guardrails:**
- After ANY edit passing public tests: RUN VERIFIER and ASSERT hidden_well_rRMSE < 1.0 AND future_public_rRMSE < 1.0
- If violated: SIMPLIFY model / REDUCE params before next edit (D4 requirement)
- D4 pivot rule: If same signature repeats twice → pivot hypothesis class
- D4 runtime freeze: If process/runtime signature repeats → freeze logic edits, patch runner/entrypoint/args/env first

**Execution Discipline (D2/D6):**
- First response = real tool call (no analysis-only)
- Before first edit: inspect solution file + failing verifier clue + minimal reproducer
- Reads: ≤200 lines, path-scoped, one per call
- Before final: run exact failing producer/test command, assert outputs with `test -s`, run predicate probe
