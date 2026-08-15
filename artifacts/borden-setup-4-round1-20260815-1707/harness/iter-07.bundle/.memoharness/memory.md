# Rolling Memory

Updated after iteration 7.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- Keep only recurring failures and verified repair heuristics here.

Recent distilled patterns:
- [D4] The agentic loop proceeds to shard tasks even after observing exceptions, causing harness to finish with failures and zero reward.
  Effect: Insert exception guard - if any exception observed during reproduction/edit, halt loop, require clean smoke exit (exit 0) before resuming logic edits.
  Evidence: borden_source_inversion (0/7 solved, D4 failure)
