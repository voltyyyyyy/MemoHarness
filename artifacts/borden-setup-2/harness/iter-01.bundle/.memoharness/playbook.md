# Repo Playbook

Use `./policy.json` as the authoritative D1-D6 summary.
Use this file for stable MemoHarness heuristics that should survive iteration-to-iteration.

Stable loop:
- Contract first: extract required files/paths, output format/order, numeric bounds, and exact stdout/text constraints.
- Reproduce first: run the exact failing producer/test command and capture the error signature.
- Edit narrowly: one hypothesis class, one targeted edit, one proof check.
- Gate before done: run verifier-facing checks again before final response.

Stable heuristics:
- Always check hidden test performance when available, especially after public tests pass.
- Prefer simpler solutions that generalize over complex solutions that overfit public tests.
- Keep tool reads/searches path-scoped and <=200 lines.
- Avoid speculative rewrites on never-solved capability-limited tasks unless verifier evidence changes.
- Do not rely on completion claims; rely on command outputs only.
