# Rolling Memory

Updated after iteration 2.

- Read `./policy.json` first and use this file only for recent distilled lessons.

Distilled failure patterns (iterations 1-2):
- **D4 process exception** (borden_source_inversion): Task finished with unhandled exception / non-zero exit. "Finished" != "passed". Must capture exact exception signature and exit code before claiming progress. Two iterations same signature → freeze logic, patch runner/env first, require one smoke exit 0.

No stable distilled patterns are available yet.
Record recurring verifier failures and verified repair heuristics here.
