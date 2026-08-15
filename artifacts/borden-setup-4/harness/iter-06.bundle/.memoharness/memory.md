# Rolling Memory

Updated after iteration 6.

- Recurring verifier failure: token overflow and TPM cap due to reading large files (e.g., session logs, console.log) without bounding.
- Proven guardrail: Keep reads path-scoped and <=200 lines; use bounded probes (grep -n -m 20 plus one narrow sed -n 'A,Bp' window) when inspecting logs.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- Record recurring verifier failures and verified repair heuristics here.
