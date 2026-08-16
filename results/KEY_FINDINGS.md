# MemoHarness × EdgeBench — Detailed Findings Report

**Task:** `borden_source_inversion` (EdgeBench 3D groundwater contaminant source inversion)
**Date of run:** 2026-08-14 → 2026-08-15
**Models:** Nemotron 3 Super 120B / Ultra 550B (NVIDIA API), inner (agent) × outer (controller) matrix
**Scope:** 4 setups × 10 iterations + 1 clean re-run (setup-4 round 2) = **50 iterations, ~21h runtime**
**Companion document:** `results/SUMMARY.md` (experiment log & data-quality audit), `results/rewards.csv` (per-iteration rewards)

This report is a **post-hoc analysis of the raw artifacts** — experience banks, verifier score
breakdowns, per-iteration harness bundles, agent rollouts, and controller logs — and goes beyond
the summary's headline numbers to characterize *why* the run behaved as it did.

---

## 1. Headline results

| Setup | inner → outer | Status | Best reward | Hidden-well rRMSE (best) | Verdict |
|---|---|---|---|---|---|
| 1 | Ultra → Super | 10/10 done | 0.071 | 2.43 (iter 1) | Flat at baseline; iter 1 slightly above, then exact baseline |
| 2 | Super → Ultra | 10/10 done (5 corrupt) | **0.123** (iter 5) | **0.86** | Only real improvement; 5 iters killed by rate limits / self-kill |
| 3 | Ultra → Ultra | 10/10 done | 0.070 | 2.62 | Flat; one dip to 0.050 (iter 7) |
| 4 (r1) | Super → Super | 10/10 done (7 corrupt + 3 wrong model) | 0.070 | 2.62 | All 10 compromised by infra/model attribution |
| 4 (r2) | Super → Super | 10/10 clean | 0.070 | 2.62 | Clean; **spike did not reproduce**; iter 9 *below* baseline (0.061) |

**Reward scale:** judge score / 100 → [0, 1]. Baseline answer (center-of-bounds solver) = **0.07012** (7.012/100).

---

## 2. Full per-iteration matrix (reward + real physics signal)

Reward alone hides the story; the verifier's `hidden_well_rRMSE` / `future_public_rRMSE` are the
actual physics signals (success threshold: rRMSE < 0.5, never reached anywhere).

| iter | setup-1 | | setup-2 | | setup-3 | | setup-4 r1 | | setup-4 r2 | |
|---|---|---|---|---|---|---|---|---|---|---|
| | rew | hid | rew | hid | rew | hid | rew | hid | rew | hid |
| 1 | 0.0714 | 2.43 | 0.0703 | 2.59 | 0.0701† | 2.62 | 0.0701† | 2.62 | 0.0701 | 2.62 |
| 2 | 0.0701 | 2.62 | 0.0 ✝ | — | 0.0701† | 2.63 | 0.0701† | 2.63 | 0.0701 | 2.62 |
| 3 | 0.0701 | 2.62 | 0.0703 | 2.59 | 0.0701 | 2.62 | 0.0701† | 2.63 | 0.0701 | 2.62 |
| 4 | 0.0701 | 2.62 | 0.0701 | 2.63 | 0.0701 | 2.62 | 0.0701† | 2.62 | 0.0701 | 2.62 |
| 5 | 0.0701 | 2.62 | **0.123** | **0.86** | 0.0701 | 2.62 | 0.0701† | 2.62 | 0.0701 | 2.62 |
| 6 | 0.0701 | 2.62 | 0.0 ✝ | — | 0.0701 | 2.62 | 0.0701† | 2.62 | 0.0701 | 2.62 |
| 7 | 0.0701 | 2.62 | 0.0716 | 2.41 | 0.050 | 2.85 | 0.0701† | 2.62 | 0.0701 | 2.62 |
| 8 | 0.0701 | 2.62 | 0.0 ✝ | — | 0.0701 | 2.62 | 0.0701‡ | 2.62 | 0.0701 | 2.62 |
| 9 | 0.0701 | 2.62 | 0.0 ✝ | — | 0.0701 | 2.62 | 0.0701‡ | 2.62 | **0.0606** | 2.53 |
| 10 | 0.0701 | 2.62 | 0.0 ✝ | — | 0.0701 | 2.62 | 0.0701‡ | 2.62 | 0.0701 | 2.62 |

† 429-rate-limit casualty / dual-loop incident ‡ controller ran the wrong model (watcher dead) ✝ infra failure (harbor exception / self-kill), reward 0.0
`hid` = hidden_well_rRMSE. The value **2.622158218303971** recurs byte-identically across 22 iterations (see Finding 1).

---

## 3. Key findings

### Finding 1 — The baseline answer is an attractor: ≥22 of 50 iterations submitted a byte-identical answer

The verifier metrics `hidden_well_rRMSE = 2.622158218303971` and
`future_public_rRMSE = 1.9252329615773216` appear **character-for-character identical across
22 iterations** (setup-1 iters 2–10, setup-3 iters 3–6/8–9, setup-4-r1 iters 1/4/6/8–10,
setup-4-r2 iter 8). Identical verifier inputs → identical `answer.json` → this is the
deterministic output of `baseline_solver.py` (center-of-bounds rectangular source).

Every agent rollout starts the same way (`cat policy.json` → `cat .memoharness/playbook.md` →
`python baseline_solver.py` → `cat answer.json`), and every iteration's D6 strategy instructs
submitting the baseline as the floor. Combined with the 30-min budget and ~2 req/min throttle,
**most agents never got past "run the baseline solver, then submit"**. Several iterations made
0–9 tool calls and still ended at the exact baseline metrics — the loop's default state is the
baseline answer.

Implication: the 0.0701±0.0001 rewards are not "the harness failing to learn" so much as
"the harness faithfully returning the known-good floor". The *learning signal* is the spread
of rRMSE values (2.4–2.85), not the reward (7.0–7.2).

### Finding 2 — The one real improvement (setup-2 iter-5, 0.070 → 0.123) is a genuine lesson-transmission event

Iteration 5 of setup-2 is the **only** iteration with materially different physics:

- hidden_well_rRMSE **2.63 → 0.86** (rmse 0.042; best-in-run by 3×)
- reward 7.0 → 12.3 (near the practical ceiling given the scoring cap — see Finding 4)

The evidence chain is intact and causal-looking:

1. **Iterations 1–4 accumulated a coherent lesson in the rolling memory.** By iter-4 the
   memory read: *"After public pass, if hidden_well_rRMSE > 0.5 OR future_public_rRMSE > 0.5 →
   STOP complex optimization, pivot to basic advection-dispersion-reaction + simple source"*,
   plus explicit complexity caps (≤10 free params, ≤2 nested loops → later hardened to ≤5/≤1).
2. **Iter-5's agent followed it.** It made 63 tool calls vs 86–95 for the other clean setup-2
   iterations, skipped the verifier-file hunting that wasted time in iter-4, analyzed the
   monitoring data directly, and submitted a *simple* near-point source at the observed peak
   (`x=250, y=230, z=221`, half-lengths 5/5/0.5, C0=200, duration 2470) with a 1D
   "point source + travel time" forward model — exactly the "simplify" guardrail.
3. The hidden-well fit improved 3×.

**However, three caveats bound this finding:**
- The harness *config* barely changed (only strategy-string text; D1–D6 structure frozen — see
  Finding 5). The mechanism was **memory text → agent compliance**, not structural adaptation.
- The spike **traded future-time extrapolation for hidden-well fit**: future_public rRMSE
  worsened 1.89 → 2.69 (the answer is a near-point source with a 2470-day duration that
  extrapolates badly forward in time).
- The loop never recognized it: the spike was logged `success: false` (see Finding 6).

### Finding 3 — The spike did not reproduce, even under perfect conditions

Setup-4 round 2 (Super→Super, throttled, watcher verified, 10/10 clean) was flat at 0.0701 —
**and its iter-9 actually scored below baseline (0.0606, hidden rRMSE 2.53)**. The one clean
run of the pairing that "should" reproduce the spike didn't. With 33 clean iterations total and
exactly one excursion, the spike is best explained as **agent-level luck within a single
30-minute trajectory**, not a harness property. The model-pairing question (does Ultra-as-
controller matter?) remains underdetermined: setup-2, the only setup with a spike, had 5/10
iterations corrupted, so its 0.123 could equally be pairing, luck, or memory state.

### Finding 4 — The reward scale is compressed into [7, 15]/100; the cap was never even binding

The judge's score anatomy (from the iter-5 breakdown):

| Component | Weight | Notes |
|---|---|---|
| format_validity | 2 | schema — trivially earned (1.0) |
| bounds_score / method / transport eq. | 3 | ~1.0 + 1.0 + 2.0 — **always earned** |
| hidden_well_prediction | 45 | rRMSE-based; score ≈ 2.0 @ rRMSE 2.62, 4.87 @ 0.86 |
| future_time_extrapolation | 30 | score 0.0 everywhere (rRMSE never below 1.75) |
| region_physics gate | — | `blocked_by_hidden_or_future_rrmse` in every iteration |
| **quality cap** | 100 | `cap15_public_only_or_very_poor_hidden` → total ≤ 15 |

Consequences:
- **Every iteration earned 5–7 fixed points** (format/bounds/method/transport) before any physics.
  The observable reward band was **[7, 15]** — baseline 7.0, "great" 12.3, ceiling 15. A 3×
  hidden-fit improvement reads as 0.070 → 0.123 (+5.3 pts).
- The cap (0.15) was **never actually binding** — raw totals were 7.0–12.3, all below 15. The
  cap text is a red herring in this run; the binding constraint is the rRMSE-based metric
  scoring itself.
- rRMSE < 0.5 (success) implies scores that would finally unlock `region_physics` points —
  the *real* ceiling is far above 15, but no iteration came close.

### Finding 5 — Harness evolution was real but shallow: text deltas, frozen structure

Across all setups, the meta-agent (controller) rewrote policy/playbook/memory every iteration
and the memory accumulation is genuinely coherent (see quotes in Finding 2). But:

- **D3 (temperature, max_tokens, top_p, candidate_count, model) never changed once** in
  setup-2's 10 iterations — identical JSON every iteration.
- D1/D2/D4/D5/D6 deltas were **strategy-string edits only** (often mere rewording); no
  structural parameters (top_k, history_keep, stop_rule, workflow, validator) ever changed.
- Every bank's diagnosis blamed D4 orchestration 10/10 (`dim_failure_counts: D4=10` in all
  four banks), yet the distilled patterns themselves complain the fix never landed:
  *"pivot_after=2 but identical config persists across 9 iterations with no strategy switch
  observed"*.

The loop **detects** failure modes and **writes** guardrails, but its only actuator is natural-
language text inside the agent's context. When the agent ignores or half-follows the text, the
loop has no structural lever to pull.

### Finding 6 — The loop's own diagnosis is right: verifier/reward misalignment + an unreachable success threshold

Two system-level bugs, one of which the distilled patterns identified themselves:

1. **False success signal.** The local repo-checks verifier returns `valid=true, pass_rate=1.0`
   (format/bounds checks) while the true reward is hidden-well-driven. Agents with
   `stop_rule: repo_checks_pass` believe they succeeded at 0.07 and stop improving. Setup-3's
   distiller produced 9 global patterns, most converging on this D4/D6 stop-rule/validator
   disconnect — plausible, actionable, and **never validated to help**.
2. **Success was mathematically unreachable.** The loop's success test is `reward >= 0.5`
   (`src/memoharness/harbor/loop.py:1078,2085`) — but the judge caps any total at 15/100 = 0.15
   when the hidden well is poor, and the fixed points guarantee the raw total stays in [7, 15].
   **No iteration could ever be marked successful** — confirmed empirically: all four banks show
   `consecutive_failures: 10, success: false` for every entry, *including the 0.123 spike*.
   The loop was optimizing with an unreachable target, which is why it kept "looping without
   termination" and why no `best` harness was ever promoted on merit.

### Finding 7 — Infrastructure consumed ~40% of round-1 data; the throttle fixed it

| Corruption class | Iterations affected |
|---|---|
| 429 rate-limit starvation (real limit ~6–8 RPM vs assumed 40) | setup-2: 6, 8–10; setup-4-r1: 1–7 |
| Agent self-kill (`pkill` its own shell) | setup-2: 2 |
| Dual-loop racing (two loops shared bank/jobs) | setup-3: 1–2 |
| Wrong outer model (watcher dead; controller ran ULTRA) | setup-4-r1: 8–10 |
| DNS (`host.docker.internal`) / wrapper crashes / port races | run-level, 14 documented bugs total |

17 of 50 iterations were corrupted or mis-attributed; every reward of exactly 0.0 is an
infrastructure failure, not a learning outcome. The round-2 configuration (token-bucket
throttle 2/min agent + 1/min controller, verified model watcher, solo loop) produced 10/10
clean iterations — **the infra fixes worked, which makes round-2's flat result the
trustworthy signal**.

### Finding 8 — What the run could not answer

- **Phase B (test-time adaptation) was never exercised.** No setup produced a harness that
  beats baseline, so the core MemoHarness claim — specializing the harness per unlabeled test
  case from the experience bank — is untested by this run.
- **Cost analysis impossible:** `cost_actual = 0.0` and token counts 0 for all 50 rows (proxy
  telemetry gap).
- **Data-quality caveats:** `results/rewards.csv` disagrees with the authoritative trial-level
  `result.json` on at least one point (setup-4-r2 iter-9: CSV 0.07012 vs trial 0.06062); the
  summary's "flat at baseline" for setup-4-r2 slightly understates the below-baseline dip.

---

## 4. Recommendations (prioritized)

1. **Fix the success threshold.** `reward >= 0.5` with a cap at 0.15 makes success
   unreachable; set the threshold relative to the achievable band (e.g., reward ≥ 0.12 or
   rRMSE-based), or the loop will keep spinning with `success: false` forever.
2. **Align the verifier signal with the reward.** The repo-checks verifier returning
   `pass_rate=1.0` at reward 0.07 is the single biggest confounder the loop itself identified.
   Either surface a hidden-well proxy to the agent (hold-out split / public-well subsample) or
   change `stop_rule` to a reward-aware condition.
3. **Report rRMSE, not capped totals, as the learning signal.** The reward compresses 3×
   physics improvements into +5 points; the loop should optimize the metric that actually
   moves (hidden/future rRMSE), with the cap applied only at selection time.
4. **Give the meta-agent structural levers.** Allow it to mutate D3/D4/D5 *parameters*
   (temperature, candidate_count, history_keep, stop_rule, pivot_after), not just strategy
   text — otherwise its distilled guardrails ("enforce pivot_after=2") can never be executed.
5. **More iterations per setup, fewer setups.** The lesson-formation chain needed ~4
   iterations of memory accumulation + 1 of action; 10 iterations with a 30-min budget is too
   few to distinguish luck from learning. With the throttle, 1–2 setups × 20+ iterations is a
   better allocation.
6. **Keep the round-2 infra baseline** (throttled proxies, verified watcher, solo loops) and
   regenerate `rewards.csv` from trial-level `result.json` files (archive layout has two
   `result.json` per iteration; the top-level one is sometimes stale/None).
7. **Fix cost telemetry** through the API proxy before any cost-reward tradeoff analysis.

---

## Appendix A — Score anatomy of the spike (setup-2 iter-5, verbatim from verifier)

```
RAW_TOTAL_SCORE 12.296
cap_reason: cap15_public_only_or_very_poor_hidden
format_score 1.0 | bounds_score 1.0 | public_sanity_score 0.0 | method_workflow_score 1.0
transport_equation_score 2.0 (7/7 hydro params matched public reference, all 5 ADE terms recognized)
metric_score_linear 7.296 (hidden_rrmse 4.867 + hidden_log 2.430; future score 0.0)
region_physics_score 0.0 (gate: blocked_by_hidden_or_future_rrmse)
hidden_well: rmse 0.042, rRMSE 0.863, log_rmse 0.031 (n=192)
future_public: rmse 0.316, rRMSE 2.687, log_rmse 0.151 (n=336)
```

## Appendix B — Agent activity (shell tool calls per iteration, from rollouts)

| setup | iter 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 27 | 35 | 54 | 2 | 3 | 9 | 3 | 0 | 0 | 35 |
| 2 | 86 | 37 | 36 | 95 | **63** | 8 | 45 | 8 | 7 | 3 |
| 3 | 65 | 72 | 28 | 0 | 0 | 3 | 43 | 0 | 18 | 24 |
| 4-r1 | 42 | 48 | 49 | 45 | 48 | 52 | 45 | 40 | 57 | 55 |
| 4-r2 | 39 | 41 | 50 | 46 | 14 | — | 30 | 38 | 47 | 20 |

The spike (setup-2 iter-5, 63 calls) is *not* the most active iteration — it's the most
focused one. Iterations with 0–9 calls still returned the exact baseline answer (Finding 1).

---

*Compiled 2026-08-16 from: `results/rewards.csv`, `results/SUMMARY.md`, `artifacts/borden-setup-{1..4}/bank.json`,
`artifacts/borden-setup-{1..4}/harness/iter-*.bundle/`, `jobs/borden-setup-*/iter-*/**/verifier/test-stdout.txt`,
`jobs/borden-setup-*/iter-*/**/agent/sessions/*/rollout-*.jsonl`, `src/memoharness/harbor/loop.py`,
`harbor-tasks/borden_source_inversion/`.*
