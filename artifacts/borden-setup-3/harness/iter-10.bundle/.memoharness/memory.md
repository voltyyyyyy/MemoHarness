# Rolling Memory

Updated after iteration 10.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- Keep only recurring failures and verified repair heuristics here.

Recent distilled patterns:
- [D5] D5 memory policy drops pivot context: summary_buffer with history_keep=6 loses early failure signatures before pivot_after=2 triggers, preventing hypothesis-class switch.
  Effect: Pivot guardrail unenforced. Increase history_keep to ≥10 or add dedicated pivot-state slot in memory; enforce D4 pivot_after guardrail in D5 strategy.
  Evidence: borden_source_inversion, borden_source_inversion
- [D4] D4/D6 reward-threshold disconnect: verifier reports valid=true with score~7 but normalized reward=0.07; stop_rule=reward_threshold never satisfied, causing infinite loop.
  Effect: Loop cannot terminate successfully. Align reward normalization with verifier score (e.g., reward = score/100) or lower min_reward to 0.1; add reward-scale debug logging.
  Evidence: borden_source_inversion, borden_source_inversion
- [D4] D4 agentic loop pivot mechanism fails to trigger: pivot_after=2 but identical config persists across 9 iterations with no strategy switch observed.
  Effect: Agent repeats same failing strategy 9×; reward stuck at 0.07 vs 0.5 threshold. Add explicit pivot enforcement: after pivot_after failures, mutate D4.strategy and log pivot event.
  Evidence: borden_source_inversion, borden_source_inversion
- [D5] D5 memory policy drops pivot context: pivot_after=2 with switch_strategy but no evidence of hypothesis class change across iterations 6-8; summary_buffer may discard failed strategy signatures.
  Effect: Increase history_keep to 10, add explicit pivot_log retention; enforce pivot_action guardrail in D5 strategy to record strategy switches.
  Evidence: borden_source_inversion
- [D6] D6 validator 'reward_check' conflicts with verifier: verifier reports valid=true, pass_rate=1.0 but reward < threshold, blocking progress despite functional correctness.
  Effect: Align validator with verifier: use 'repo_checks' validator and track score improvement separately; decouple pass/fail from optimization reward.
  Evidence: borden_source_inversion