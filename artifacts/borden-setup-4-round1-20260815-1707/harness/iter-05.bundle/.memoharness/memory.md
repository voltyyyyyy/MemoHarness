# Rolling Memory

Updated after iteration 5.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- Keep only recurring failures and verified repair heuristics here.

Recent distilled patterns:
- [D4] The agentic loop workflow proceeds to shard tasks even after observing exceptions, causing the harness to finish with failures and zero reward.
  Effect: Insert an exception guard: if any exception is observed during reproduction or edit, halt the loop, require a clean smoke exit (exit 0) before resuming logic edits. Change D4 strategy to abort on observed exceptions.
  Evidence: borden_source_inversion
