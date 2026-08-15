# Rolling Memory

Updated after iteration 8.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- Keep only recurring failures and verified repair heuristics here.

Recent distilled patterns:
- [D4] The agentic loop workflow proceeds to shard tasks even after observing exceptions, causing the harness to finish with failures and zero reward.
  Effect: Insert an exception guard: if any exception is observed during reproduction or edit, halt the loop, require a clean smoke exit (exit 0) before resuming logic edits. Change D4 strategy to abort on observed exceptions.
  Evidence: borden_source_inversion

Task-specific notes (borden_source_inversion - 0/8 solved, D4 primary):
- This is a PDE inverse problem (source inversion for advection-dispersion-reaction equation)
- Verifier metrics show: hidden_well_rRMSE=2.62 (poor), future_public_rRMSE=1.93 (poor), hidden_well_log_rmse=0.108, future_public_log_rmse=0.185
- Transport equation terms recognized (time, advection, dispersion, reaction, source) but region_physics_score=0.0 and hidden_rrmse_score=0.0
- Public hydro parameters matched (7/7 near reference)
- Root cause likely: numerical solver instability or incorrect boundary/initial conditions for hidden wells
- Do NOT proceed to shard tasks if any exception occurs during PDE solver setup or inversion
- Smoke test: run a minimal forward solve with known parameters before attempting inverse
