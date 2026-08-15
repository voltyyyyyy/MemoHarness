# MemoHarness × EdgeBench — Experiment Log & Data-Quality Audit

**Date:** 2026-08-14 → 2026-08-15
**Task:** `borden_source_inversion` (EdgeBench), 10 iterations × 4 setups (inner×outer model matrix)
**Models:** Nemotron 3 Super 120B / Ultra 550B via NVIDIA API
**Reward scale:** 0–1 (judge score /100). Baseline answer = **0.07012**. "Flat at baseline" means the agent produces a structurally-valid but uncalibrated answer — the hidden-well prediction (45/100 pts) is what learning must lift.

---

## 1. Result summary (as of this writing)

| Setup | inner → outer | Status | Best | Verdict |
|---|---|---|---|---|
| 1 | Ultra → Super | 10/10 done | 0.071 (iter 1) | Clean run; **flat at baseline** — no learning lift |
| 2 | Super → Ultra | 10/10 done | **0.123** (iter 5) | Only real improvement observed; 5 iters corrupted by rate limits/self-kill |
| 3 | Ultra → Ultra | 10/10 done | 0.070 | Clean (iters 3–10); flat, one dip (0.050) |
| 4 | Super → Super | 10/10 done (round 1) | 0.070 (iter 8) | **7/10 iters corrupted** (rate limits); controller ran wrong model (ultra) — **round 2 queued** |

Full per-iteration rewards with quality notes: **`results/rewards.csv`**.

**Headline:** The harness-learning loop ran end-to-end, but did **not** lift rewards above baseline except setup-2 iter-5 (0.123). All other non-corrupt iterations sit at 0.070 ± 0.001. Whether this reflects a genuine ceiling of the 30-min agent budget on this task, or the harness needing more iterations, is undetermined — the run was heavily compromised by infrastructure issues (below).

---

## 2. Timeline of the run (all significant events)

| Time | Event |
|---|---|
| 08-14 21:00 | Smoke run #1 → found 3 bugs: cp1252 prompt pipe, WSLENV key loss, summary-write crash |
| 08-14 22:16 | Smoke run #2 → discovered codex wrapper self-recursion (cp overwrote real binary via symlink); loop completed without crash after fixes |
| 08-14 23:25 | Matrix wave-1 launch #1 → instant fail: `harbor` not on PATH (`WinError 2`) |
| 08-14 23:27 | Wave-1 launch #2 → ran; both setups stalled at ~01:00 in **distiller infinite retry** (`host.docker.internal` unresolvable from Windows host) |
| 08-15 07:27 | Wave-1 8h budget expired → loops killed; wrapper then crashed (`fork: Resource temporarily unavailable`) |
| 08-15 07:29 | **UAC fix applied**: `127.0.0.1 host.docker.internal` added to Windows hosts file (user-approved) |
| 08-15 07:31 | Wave-1 relaunch #2 (16h budgets) → setup-1 completed 10/10 clean at 10:12 |
| 08-15 10:11 | **setup-2 loop crashed**: distiller `RateLimitError 429` after 1 retry (hardcoded limit) — raised to 10 retries in `src/memoharness/llm/retry.py` |
| 08-15 10:18 | Recovered wrapper auto-started wave 2 (setups 3+4) |
| 08-15 10:41 | **Dual-loop incident**: second `run_matrix.sh 3 4` launched on top → 2 loops racing per setup (setups 3/4, iters 1–2) |
| 08-15 11:26 | Killed everything; resumed setup-3 solo (iters 3–10, clean) → done 13:28 |
| 08-15 13:39 | Resumed setup-4 (iters 4–10); **watcher had died** → its controller ran ULTRA instead of SUPER (wrong outer model) |
| 08-15 14:20–14:37 | Rate-limit root cause found: **real account limit ≈ 6–8 RPM, not 40** (runbook assumption wrong). Added token-bucket throttle to `monitoring/api_log_proxy.py` (`--rate-limit`), tuned to 2/min agent + 1/min controller, burst=1 |
| 08-15 16:22 | Watcher restarted + verified (setup-4 → super) |
| 08-15 ~17:00 | setup-4 round-1 completes (10/10) → **round-2 clean re-run queued** |

---

## 3. Every bug found & fixed (for the record)

| # | Bug | Root cause | Fix (file) |
|---|---|---|---|
| 1 | Controller prompt rejected: *"input is not valid UTF-8"* | Python Popen text pipes used cp1252 on Windows; the em dash in `Iteration 1: N entries — …` encoded to 0x97 | `PYTHONUTF8=1` in `run_matrix.sh` + launch env |
| 2 | Token telemetry 0 / *"Failed to convert Codex events"* | harbor read session JSONL with cp1252 | same `PYTHONUTF8=1` (UTF-8 mode) |
| 3 | Controller: *"Missing environment variable OPENAI_API_KEY"* | WSLENV propagation through `wsl.exe` is intermittent (drops on systemd distros) | WSL `codex` wrapper at `/usr/local/bin/codex` injects key from `~/.codex/secret.env` |
| 4 | Controller hung forever, no output | Wrapper bug: `cp` followed the `/usr/local/bin/codex` symlink and **overwrote the real codex.js** → wrapper exec'd itself recursively | `npm i -g @openai/codex` + `rm` symlink + real wrapper file |
| 5 | Final crash: `FileNotFoundError … harness/tmp*.tmp` | `_atomic_write_text` assumed parent dir exists | `path.parent.mkdir(parents=True, exist_ok=True)` in `loop.py` |
| 6 | `WinError 2` on `harbor run` | `.venv/Scripts` not on PATH for subprocesses | PATH export inside `run_matrix.sh` |
| 7 | Controllers hit dead port :8091 | WSL config `base_url` never updated per wave; run_matrix synced model but not port | Dedicated controller proxy on :8092 + config point; run_matrix manages it |
| 8 | Wrong outer model raced at launch | Shared WSL config.toml; parallel `sed` syncs raced | `scripts/controller_model_watcher.sh` flips model per setup when a controller call starts |
| 9 | Distiller crash on 429 | `_RATE_LIMIT_RETRY_LIMIT = 1` hardcoded | Raised to 10 (`src/memoharness/llm/retry.py`) |
| 10 | **429 starvation** (the big one) | **Account limit is ~6–8 RPM, not 40**; super agents burst past it; codex's 429 retries compound | Token-bucket throttle in `monitoring/api_log_proxy.py` (`--rate-limit`, `--burst`); running values: agent 2/min, controller 1/min, burst 1 |
| 11 | Duplicate proxies silently serving stale config | Old proxy processes survived PID-mismatched kills (Windows PID reuse) | Full purge + verify one listener per port |
| 12 | `host.docker.internal` unresolvable on host | Docker Desktop never registered it in Windows hosts | UAC-approved hosts entry (permanent) |
| 13 | run_matrix wrapper hung/stuck at batch boundary | msys fork exhaustion after 8h | Recovery: kill + relaunch; budgets raised to 16h |
| 14 | Dual-loop racing (setups 3/4) | Second `run_matrix.sh` launched while recovered wrapper already ran wave 2 | Human error; audited; resumed clean solo |

---

## 4. Rate-limit forensics (important for any future run)

- Runbook claimed **40 RPM** — **wrong for this key**. Direct measurements: 30 req @ 1/s → 5 OK; 10 req @ 6s spacing → 4 OK; sustained ≈ **6–8 req/min**, possibly 40/10-min windowed.
- Super agents (~4.3 req/min average with bursts) starved; ultra agents (~3.1 req/min) survived by luck.
- Each 429 → codex retry → another request → self-sustaining starvation loop.
- **Going forward**: run max 1–2 setups, throttled proxies (2/min agent, 1/min controller, burst 1). Total 3/min ≈ 30/10min — safe margin.
- 429s are visible per-exchange in `logs/api/*.jsonl` (`status: 429`) and `logs/api/*.raw/`.

---

## 5. Where everything is logged (artifact map)

| What | Path |
|---|---|
| Per-setup API exchanges (full req/resp bodies, model, latency, status) | `logs/api/setup-{1,2,3,4}.jsonl` |
| Raw model streams incl. `reasoning_content` | `logs/api/setup-N.raw/*.ws` / `*.sse` |
| Controller API traffic (via :8092) | `logs/api/controller.jsonl` (model per exchange — use to verify outer model attribution) |
| Wave-1 controller traffic (via :8091 fallback) | `logs/api/controller-fallback.jsonl` |
| Run logs (iterations, rewards, controller calls) | `logs/sweep/setup-N.out` |
| Model-flip watcher log | `logs/sweep/watcher.out` |
| Experience bank (rewards, diagnosis, deltas) | `artifacts/borden-setup-N/bank.pkl.json` |
| Harness snapshots per iteration | `artifacts/borden-setup-N/harness/iter-NN.bundle/` |
| Final harness bundles | `setups/setup-N/harness_codex/` |
| Trial results + score breakdowns | `jobs/borden-setup-N/iter-NN/*/result.json` |
| Agent tool transcripts | `jobs/borden-setup-N/iter-NN/*/agent/codex.txt` |
| Controller transcripts/prompts | `artifacts/borden-setup-N/controller/call-*.output.log` + `.prompt.txt` |
| **This audit + reward CSV** | `results/SUMMARY.md`, `results/rewards.csv` |

**Attribution caveats (round 1):**
- setup-2 iters 1–7: controller traffic in `controller-fallback.jsonl` (wave 1) — first controller call ran SUPER (wrong; should be ultra).
- setup-4 iters 8–10 (round 1): controller ran **ULTRA** (watcher dead 13:27–16:22) — verify via `controller.jsonl` model field. Round 2 fixes this.
- setup-3 iters 1–2: dual-loop incident (two loops shared the bank/jobs).
- setup-4 iters 1–7: rate-limit casualties (429 starvation), not learning outcomes.

---

## 6. Round-2 plan (clean setup-4)

1. Archive round-1 state → `artifacts/borden-setup-4-round1/`, `jobs/borden-setup-4-round1/`, `logs/api/setup-4-round1.jsonl`, `logs/sweep/setup-4-round1.out`
2. Reset harness to base bundle (`configs/harness_codex`)
3. Fresh bank (fresh `artifacts/borden-setup-4/`)
4. Throttled proxies (8091: 2/min burst 1; 8092: 1/min burst 1) + **verified** watcher (setup-4 → super)
5. Solo loop, 10 iterations, ~4–6h (paced by throttle)

---

## 7. Round-2 results (clean setup-4 re-run, completed)

**Setup-4 round 2 (Super inner → Super outer, throttled, watcher verified):**

| iter | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| reward | 0.0701 | 0.0701 | 0.0701 | 0.0701 | 0.0701 | 0.0701 | 0.0701 | 0.0701 | 0.0701 | 0.0701 |

10/10 clean iterations, zero rate-limit casualties, **all at baseline** — the Super↔Super pairing did not reproduce setup-2's 0.123 spike.

## 8. Final verdict

- The MemoHarness loop ran end-to-end on all 4 matrix setups + 1 clean re-run (50 total iterations, ~21h of runtime).
- Harness evolution was real (meta-agent rewrote policy/instructions/memory each iteration; memory accumulated coherent distilled lessons) but **never lifted reward above the 0.070 baseline except setup-2 iter-5 (0.123)**.
- The 0.123 spike proves the task is improvable within the setup; its non-reproduction across 3 other clean setups suggests the improvement was agent-luck rather than harness-driven learning within 10 iterations.
- Infrastructure (real API limit ≈6-8 RPM vs assumed 40; DNS; model-config races) consumed ~40% of round-1 data; round-2 was fully clean.
- **Data files:** results/rewards.csv (50 rows, annotated), results/site/ (interactive observability, deployed to GitHub Pages), this file.
