# MemoHarness × EdgeBench — From-Scratch Install & Experiment Runbook

Run the **MemoHarness harness-optimization loop** on the **borden_source_inversion**
EdgeBench task with **Nemotron 3 (super/ultra) via NVIDIA API**, in 4 outer×inner model
configurations, with full API-level logging (requests, responses, reasoning traces).

This guide takes a **fresh machine** (e.g. your home desktop: 5700X / 32 GB / RTX 5060)
from zero to a finished 4-setup run. Every command is copy-pasteable. Windows paths
assume **git-bash** (Git for Windows); Linux differences are noted inline.

---

## 1. What you're building

```
Desktop (Docker Engine required)
│
├─ Harbor (local, --env docker — no Daytona, no cloud sandboxes)
│   └─ local task: harbor-tasks/borden_source_inversion/   ← EdgeBench task, Harbor-wrapped
│       environment/Dockerfile   (merges EdgeBench work + judge images)
│       instruction.md           (borden agent query)
│       tests/test.sh            (runs judge → writes /logs/verifier/reward.txt)
│
├─ MemoHarness outer loop  (src/memoharness/harbor/loop.py, patched for local datasets)
│   10 iterations × { agent run → bank → distill → controller rewrites harness bundle → next }
│
├─ Inner agent      = codex CLI inside the Harbor sandbox (Nemotron via NVIDIA API)
├─ Outer controller = codex CLI on the host — inside WSL on Windows, native on Linux
│
└─ Logging proxy  monitoring/api_log_proxy.py   (one per setup, ports 8088–8091)
    ├─ translates Responses API ↔ Chat Completions (codex speaks Responses; NVIDIA speaks Chat)
    ├─ supports BOTH transports: HTTP/SSE and WebSocket (codex picks either, version-dependent)
    └─ logs every exchange → logs/api/<setup>.jsonl + raw streams → logs/api/<setup>.raw/
         (full request/response bodies incl. `reasoning_content` and `usage`)
```

Experiment matrix (outer = controller model, inner = agent model):

| Setup | inner (agent) | outer (controller) | proxy port |
|---|---|---|---|
| setup-1 | Nemotron 3 Ultra 550B A55B | Nemotron 3 Super 120B A12B | 8088 |
| setup-2 | Nemotron 3 Super 120B A12B | Nemotron 3 Ultra 550B A55B | 8089 |
| setup-3 | Ultra | Ultra | 8090 |
| setup-4 | Super | Super | 8091 |

---

## 2. Prerequisites

### Hardware
- **8+ vCPU / 32 GB RAM** (your desktop fits). One task at a time is comfortable;
  2 setups in parallel needs ~16 threads and ~30 GB.
- ~60 GB free disk.
- **GPU is NOT used** — models are API calls. (RTX 5060 sits idle; don't serve local models,
  8 GB VRAM is far too small for EdgeBench-grade work.)

### Accounts / keys
- **NVIDIA API key** (`nvapi-...`) with access to:
  - `nvidia/nemotron-3-super-120b-a12b`
  - `nvidia/nemotron-3-ultra-550b-a55b`
- Rate limit is typically **40 RPM** → run **at most 2 setups in parallel**.
  > ⚠️ **2026-08-15 field correction:** measured on this key it is ~6–8 RPM
  > (≈40/10-min windowed), NOT 40. Use the proxy throttle
  > (`--rate-limit 2 --burst 1` per agent, `--rate-limit 1 --burst 1` controller)
  > and run ONE setup at a time. Full forensics: `results/SUMMARY.md`.

### Software (installed below)
- Git, Python ≥ 3.10 (3.12 tested), Docker Engine / Docker Desktop (Windows: use WSL2 backend),
  and on Windows: WSL2 + a Linux distro (for the controller codex CLI).

### Network access
- `integrate.api.nvidia.com` (model API), `huggingface.co` (benchmark JSONs),
  `github.com` (repos, codex npm package inside sandboxes), Docker registries.

---

## 3. Fresh-machine bootstrap

### 3.1 Clone the repos

```bash
mkdir -p ~/projects && cd ~/projects
git clone https://github.com/voltyyyyyy/MemoHarness.git
git clone https://github.com/ByteDance-Seed/EdgeBench.git
# MemoHarness contains everything this runbook needs: harbor-tasks/, monitoring/,
# setups/, run_matrix.sh, EXPERIMENT_RUNBOOK.md (the loop.py patch is committed).
```

### 3.2 MemoHarness Python environment

```bash
cd ~/projects/MemoHarness
python -m venv .venv
# Windows:  .venv/Scripts/python -m pip install -e ".[dev,harbor]"
# Linux:    .venv/bin/python -m pip install -e ".[dev,harbor]"
.venv/Scripts/python -m pip install -e ".[dev,harbor]"
```

> `.venv` is gitignored — always recreate it after cloning. The `.[harbor]` extra pulls
> `harbor` (the eval framework) and `daytona` (unused here — we run `--env docker`).

Make `harbor` findable by subprocesses (the loop spawns `harbor run`):

```bash
# Windows (git-bash):
export PATH="$PWD/.venv/Scripts:$PATH"
# Linux:
export PATH="$PWD/.venv/bin:$PATH"
```

Verify: `.venv/Scripts/harbor --version` → `0.21.0` (or newer; CLI probing is automatic).

### 3.3 EdgeBench / SForge environment + benchmark images

```bash
cd ~/projects/EdgeBench
python -m venv .venv
.venv/Scripts/python -m pip install sforge
.venv/Scripts/sforge fetch-tasks edgebench          # benchmark JSONs → ./tasks/
.venv/Scripts/sforge pull --task borden_source_inversion --registry seededge
```

The pull downloads and retags the two images the Harbor task builds from
(re-check tags in `tasks/borden_source_inversion.json` if upstream changes them):

- `edgebench.work.borden_source_inversion:f389fcf94240`
  (workspace at `/home/workspace/borden_inverse`)
- `edgebench.judge.borden_source_inversion:cc54d4fd7006`
  (scorer at `/opt/borden_scoring`)

### 3.4 Docker

- **Linux**: `apt install docker.io` / `dnf install docker` + start the daemon.
- **Windows (Docker Desktop)**: Settings → Resources → set **Memory ≥ 16 GB**
  (8 GB default is too tight for Harbor builds + judge containers), keep WSL2 backend.
- Confirm: `docker run --rm hello-world` succeeds.

### 3.5 Controller codex CLI (host side)

The outer loop shells out to `codex exec` (`controller_command: codex`).

**Windows: install codex inside WSL and configure it.**

```bash
# inside WSL (Ubuntu):
npm install -g @openai/codex        # or: curl -fsSL https://codex.openai.com/install.sh | bash
codex --version                     # should be 0.147.x or newer

# discover the Windows host IP as seen from WSL (the WSL default gateway):
ip route | grep default | awk '{print $3}'     # e.g. 172.27.176.1

mkdir -p ~/.codex
cat > ~/.codex/config.toml <<EOF
model_provider = "memoharness_nvidia"
model = "nvidia/nemotron-3-super-120b-a12b"

[model_providers.memoharness_nvidia]
name = "memoharness_nvidia"
base_url = "http://<WINDOWS_HOST_IP>:8091/v1"
env_key = "OPENAI_API_KEY"
requires_openai_auth = true
supports_websockets = false
EOF
printf '{"OPENAI_API_KEY":"<YOUR_NVAPI_KEY>"}' > ~/.codex/auth.json
chmod 600 ~/.codex/auth.json
```

**Linux: same config, but** `base_url = "http://localhost:8091/v1"` (the proxy runs on
the same host), and you can put the key in `~/.codex/auth.json` or the environment.

Hard-won facts (do not skip):

- WSL → Windows `localhost` is unreliable; **always use the gateway IP** in `base_url`.
- **`base_url` must end in `/v1`** — otherwise codex calls `/responses` instead of
  `/v1/responses` and the proxy 404s.
- `~/.profile` / `~/.bashrc` exports are **not** reliably loaded by `bash -lc` (how
  MemoHarness invokes codex). Propagate the key with **WSLENV** from every shell that
  launches the matrix (see §3.6).
- `run_matrix.sh` rewrites the `model = ...` line per setup (outer tier) automatically.

### 3.6 Environment variables (every shell that launches experiments)

```bash
export NVIDIA_API_KEY="nvapi-..."
export ANTHROPIC_AUTH_TOKEN="$NVIDIA_API_KEY"     # controller codex (host side)
export OPENAI_API_KEY="$NVIDIA_API_KEY"           # WSL controller via WSLENV
export WSLENV="${WSLENV:+$WSLENV:}OPENAI_API_KEY" # Windows only
export PATH="$PWD/.venv/Scripts:$PATH"            # Windows only (see §3.2)
```

---

## 4. Build the borden Harbor task + verifier smoke test

The task wrapper is already in the repo (`harbor-tasks/borden_source_inversion/`):
`task.toml`, `instruction.md`, `environment/Dockerfile`, `tests/test.sh`.

Sanity-check the judge → reward pipeline **without** the agent (baseline answer should
score 7.012/100 → reward 0.07012):

```bash
cd ~/projects/MemoHarness
docker build -t borden-env-smoke \
  -f harbor-tasks/borden_source_inversion/environment/Dockerfile \
  harbor-tasks/borden_source_inversion

# Windows (git-bash) path mount; Linux uses /home/<user>/projects/...
docker run --rm \
  -v "$PWD/harbor-tasks/borden_source_inversion/tests:/tests:ro" \
  borden-env-smoke \
  bash -c "cd /home/workspace/borden_inverse && bash /tests/test.sh && cat /logs/verifier/reward.txt"

# expected output: 0.07012
```

---

## 5. Generate the 4 setups

```bash
cd ~/projects/MemoHarness
.venv/Scripts/python setups/generate_setups.py
```

Produces `setups/setup-{1..4}/` (gitignored, regenerable):

- `experiment.json` — per-setup wiring: `active_model` (inner), `controller_model` +
  `controller_env.ANTHROPIC_MODEL` (outer), proxy port, NVIDIA provider
  (`api_key_env: NVIDIA_API_KEY`), `wire_api: "responses"`, local dataset
  (`borden@local`), 10 iterations, agent timeout 1800 s, verifier 1200 s,
  canary OFF, `--env docker`, no Daytona keys, controller timeout 1800 s.
- `harness_codex/` — a private copy of the harness bundle per setup (the outer loop
  rewrites it; never share one bundle between concurrent setups).

---

## 6. One-iteration smoke test (before committing 8 h)

```bash
cd ~/projects/MemoHarness
export NVIDIA_API_KEY="nvapi-..." ANTHROPIC_AUTH_TOKEN="$NVIDIA_API_KEY" \
       OPENAI_API_KEY="$NVIDIA_API_KEY" WSLENV="${WSLENV:+$WSLENV:}OPENAI_API_KEY"
export PATH="$PWD/.venv/Scripts:$PATH"

# start the setup-4 proxy in a second terminal:
.venv/Scripts/python monitoring/api_log_proxy.py --port 8091 --setup setup-4 \
  --openai-target https://integrate.api.nvidia.com/v1 \
  --anthropic-target https://integrate.api.nvidia.com/anthropic \
  --log-dir logs/api

# then run one iteration (allow ~45 min: agent + controller):
timeout 2700 .venv/Scripts/python -m memoharness.harbor.loop \
  --config setups/setup-4/experiment.json --iterations 1
```

Success signals:

```
Iteration 1: 1 cases — mean reward 0.070 — total tokens <n>
Bank now has 1 entries.
```

`logs/api/setup-4.jsonl` shows `websocket 200` exchanges (sandbox agent) and
`http_sse 200` (controller). `jobs/borden-setup-4/*/result.json` shows
`"reward": 0.0702`.

---

## 7. Run the matrix

```bash
cd ~/projects/MemoHarness
export NVIDIA_API_KEY="nvapi-..."
bash run_matrix.sh             # setups (1,2) in parallel, then (3,4); 8 h budget each
bash run_matrix.sh 1           # one setup at a time (safest on a fresh box)
bash run_matrix.sh --dry-run   # print the plan without running
```

`run_matrix.sh`:

- regenerates the setups (idempotent),
- starts one proxy per setup (ports 8088–8091),
- syncs the outer model into the WSL codex config,
- runs `memoharness --config setups/setup-N/experiment.json` under a
  `MATRIX_BUDGET_SEC` wall-clock cap (default 28800 s = 8 h),
- batches pairs to respect the 40 RPM limit,
- propagates the API key via WSLENV.

Budget: 10 iterations × (~6 min agent + ~30–40 min controller) ≈ **6–8 h per setup**.
Two parallel waves ≈ ~16 h wall-clock for all four. Reduce with
`--iterations 5` (≈3.5 h/setup) if the controller speed bothers you.

---

## 8. Monitoring

| What | Where |
|---|---|
| Live progress | `tail -f logs/sweep/setup-N.out` |
| Per-iteration rewards | `grep "mean reward" logs/sweep/setup-N.out` |
| API exchanges (per setup) | `logs/api/setup-N.jsonl` (JSONL: req + resp bodies, model, latency) |
| Raw model streams (reasoning) | `logs/api/setup-N.raw/*.sse` and `*.ws` |
| Controller transcripts | `artifacts/borden-setup-N/controller/call-*.output.log` |
| Trial results | `jobs/borden-setup-N/iter-XX/*/result.json` |
| Sandbox agent streams | `jobs/borden-setup-N/iter-XX/*/agent/codex.txt` |

Quick summary:

```bash
grep -E "Iteration [0-9]+:|Bank now" logs/sweep/setup-N.out
```

---

## 9. Results & comparison

- **Bank** per setup: `artifacts/borden-setup-N/bank.pkl` + `bank.pkl.json` (readable).
- **Best harness**: `Selected primary best harness ...` is logged at run end; bundle
  archived under `artifacts/borden-setup-N/harness/`.
- **Cross-setup**: compare per-iteration `mean reward` curves from the four
  `logs/sweep/setup-N.out` files; use `logs/api/` to attribute behavior to the model
  (reasoning depth, tool-call patterns, token spend).
- Expected starting point: baseline answer scores **0.070**; the harness learning is
  supposed to lift it across the 10 iterations.

Cost guidance: super ≈ $5–15 per 12 h cell; ultra ≈ 2–4× more; compute is free on your
desktop (just electricity, ~200 W under load).

---

## 10. Troubleshooting (all verified fixes)

| Symptom | Cause | Fix |
|---|---|---|
| `WinError 2` on `harbor run` | `harbor` not on PATH for subprocesses | `export PATH="$PWD/.venv/Scripts:$PATH"` |
| Sandbox: `failed to connect to websocket ... /v1/responses` | sandbox codex always uses WS | Proxy handles WS; make sure the proxy is running on the configured port |
| Proxy answers with old behavior / 404 not proxied | stale proxy process still bound | Kill by PID: `netstat -ano | grep ":8091" | grep LISTEN` → `taskkill //PID <pid> //F` |
| Controller: `Missing environment variable: OPENAI_API_KEY` | key not propagated into WSL | `export OPENAI_API_KEY=... WSLENV=...OPENAI_API_KEY` in the launching shell |
| Controller connects to `api.openai.com` | WSL codex config missing/unset | Write `~/.codex/config.toml` per §3.5 |
| Controller: `/responses` 404 | `base_url` missing `/v1` | End `base_url` with `/v1` |
| `wire_api = "chat" is no longer supported` | codex ≥ 0.147 removed chat wire | Use `wire_api = "responses"`; proxy translates to chat for NVIDIA |
| codex hangs after WS streaming completes | missing WS close frame | Proxy sends close frame (built in) |
| Trial 400 `model field is required` | malformed request reached NVIDIA | Restart proxy with current code; ensure sandbox provider config is complete |
| `OutputTextDelta without active item` | `output_item.added` must use `item` field (not `output`) | Proxy emits `item` (built in) |
| Controller call > 30 min | reasoning model + large prompt | `controller_timeout_seconds: 1800` caps attempts; reduce `iterations` |
| 429 rate limits | 40 RPM key | Never run > 2 setups in parallel |
| `harbor --version` silent exit 1 after moving the repo | stale `.exe` wrapper | `pip install --force-reinstall --no-deps harbor` |
| Editable import broken after moving/cloning | `.pth` points elsewhere | recreate venv (or `pip install -e .` again) |

---

## 11. Per-machine facts checklist (re-derive on every new box)

- [ ] WSL→Windows host IP (controller base_url): `wsl bash -lc 'ip route' | grep default | awk '{print $3}'`
- [ ] Sandbox→host reachability: `host.docker.internal` (Docker Desktop) or bridge gateway IP
- [ ] NVIDIA model IDs: `nvidia/nemotron-3-super-120b-a12b`, `nvidia/nemotron-3-ultra-550b-a55b`
- [ ] EdgeBench image tags: re-read `EdgeBench/tasks/borden_source_inversion.json`
      (`work.image_tag`, `judge.image_tag`) and keep `environment/Dockerfile` in sync
- [ ] NVIDIA endpoints: OpenAI-compatible `https://integrate.api.nvidia.com/v1`,
      Anthropic-compatible `https://integrate.api.nvidia.com/anthropic`
- [ ] Docker Desktop memory ≥ 16 GB
- [ ] **Rotate the API key** after any session where it was shared in chat logs
