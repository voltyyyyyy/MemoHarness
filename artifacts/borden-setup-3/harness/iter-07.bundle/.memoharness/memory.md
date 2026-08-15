# Rolling Memory

Updated after iteration 7.

- Read `./policy.json` first and use this file only for recent distilled lessons.
- Keep only recurring failures and verified repair heuristics here.

Recent distilled patterns:
- [D6] D6 validator 'repo_checks' passes (verifier valid=true) but reward computation yields 0.07. Post-process validation doesn't match reward metric, so agent believes success while optimizer sees failure.
  Effect: Validator/reward gap blocks learning. Align D6 validator with reward: add 'reward_probe': true to D6 strategy, or set D6 validator to 'reward_check' with threshold.
  Evidence: borden_source_inversion, borden_source_inversion
- [D4] D4 pivot strategy ('If signature repeats twice, pivot hypothesis class') never activates across 6 identical failures. Same verifier signature repeats without hypothesis class change, wasting iterations.
  Effect: 6 consecutive iterations with no pivot. Add D4 config: 'pivot_after': 2, 'pivot_action': 'switch_strategy', and enforce via D5 memory guardrail.
  Evidence: borden_source_inversion, borden_source_inversion
- [D4] D4 stop_rule 'repo_checks_pass' triggers on verifier pass (score 7.012, pass_rate 1.0) but reward remains 0.07, indicating verifier/reward misalignment. Agent loops 6× without progress because stop condition satisfies but true objective fails.
  Effect: Reward stuck at 0.07 despite verifier pass. Change D4 stop_rule to 'reward_threshold' with min_reward > 0.5, or add reward probe to D6 validator.
  Evidence: borden_source_inversion, borden_source_inversion