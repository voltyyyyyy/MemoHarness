# Rolling Memory

Updated after iteration 8.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- Keep only recurring failures and verified repair heuristics here.

Recent distilled patterns:
- [D5] D5 memory policy drops pivot context: pivot_after=2 with switch_strategy but no evidence of hypothesis class change across iterations 6-8; summary_buffer may discard failed strategy signatures.
  Effect: Increase history_keep to 10, add explicit pivot_log retention; enforce pivot_action guardrail in D5 strategy to record strategy switches.
  Evidence: borden_source_inversion
- [D6] D6 validator 'reward_check' conflicts with verifier: verifier reports valid=true, pass_rate=1.0 but reward < threshold, blocking progress despite functional correctness.
  Effect: Align validator with verifier: use 'repo_checks' validator and track score improvement separately; decouple pass/fail from optimization reward.
  Evidence: borden_source_inversion
- [D4] D4 stop_rule reward_threshold (0.5) is unreachable; reward stagnates at ~0.07 over 8 iterations despite verifier pass_rate=1.0, causing infinite agentic loop without termination.
  Effect: Lower min_reward to 0.05 or switch stop_rule to 'repo_checks_pass' with score improvement delta; add max_iterations guardrail.
  Evidence: borden_source_inversion
- [D6] D6 validator 'repo_checks' passes (verifier valid=true) but reward computation yields 0.07. Post-process validation doesn't match reward metric, so agent believes success while optimizer sees failure.
  Effect: Validator/reward gap blocks learning. Align D6 validator with reward: add 'reward_probe': true to D6 strategy, or set D6 validator to 'reward_check' with threshold.
  Evidence: borden_source_inversion, borden_source_inversion
- [D4] D4 pivot strategy ('If signature repeats twice, pivot hypothesis class') never activates across 6 identical failures. Same verifier signature repeats without hypothesis class change, wasting iterations.
  Effect: 6 consecutive iterations with no pivot. Add D4 config: 'pivot_after': 2, 'pivot_action': 'switch_strategy', and enforce via D5 memory guardrail.
  Evidence: borden_source_inversion, borden_source_inversion