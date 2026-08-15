# Rolling Memory

Updated after iteration 3.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- **Iteration 3 failure: API rate limit (429 Too Many Requests)** - The Codex agent was making good progress on borden_source_inversion (completed 7 todo items: baseline solver, data examination, 3D ADE forward model, L-BFGS-B optimization, answer.json update, schema/bounds verification, public RMSE evaluation) before the rate limit killed the session. This is an environment/external failure, not a logic or harness failure.
- **No stable distilled patterns are available yet** - The agent never reached the verifier because it was killed by rate limits.
- Record recurring verifier failures and verified repair heuristics here.
