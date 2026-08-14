# MemoHarness × EdgeBench Experiment Runbook

How to run the **MemoHarness harness-optimization loop** on the **borden_source_inversion**
EdgeBench task with **Nemotron 3 (super/ultra) via NVIDIA API**, in 4 outer×inner model
configurations, with **full API-level logging (requests, responses, reasoning traces)**.

This runbook is written so an agent can reproduce the entire setup from scratch.

---

## 1. Architecture

```
Host (Linux, or Windows + WSL2; Docker Engine required)
│
├─ Harbor (local, --env docker, no Daytona)
│   └─ local task: harbor-tasks/borden_source_inversion/   ← EdgeBench task, Harbor-wrapped
│       environment/Dockerfile   (merges EdgeBench work + judge images)
│       instruction.md           (borden agent query)
│       tests/test.sh            (runs judge → writes /logs/verifier/reward.txt)
│
├─ MemoHarness outer loop  (src/memoharness/harbor/loop.py, patched for local datasets)
│   10 iterations × { agent run → bank → distill → controller rewrites bundle → next }
│
├─ Inner agent  = codex CLI inside the Harbor sandbox (Nemotron super/ultra via API)
├─ Outer controller = codex CLI on the host, inside WSL (Windows) or native (Linux)
│
└─ Logging proxy  monitoring/api_log_proxy.py   (one instance per setup, ports 8088-8091)
    ├─ translates Responses API ↔ Chat Completions (codex speaks Responses; NVIDIA speaks Chat)
    ├─ supports BOTH transports: HTTP/SSE and WebSocket (codex picks either, version/env dependent)
    └─ logs every exchange → logs/api/<setup>.jsonl + raw upstream streams → logs/api/<setup>.raw/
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
- **Linux box or Windows machine with WSL2 + Docker Engine** (Docker Desktop works for the
  sandboxes; the controller codex CLI must run in WSL on Windows).
- ≥ 8 vCPU / 32 GB RAM for the borden task (1 task at a time). 16 vCPU / 32 GB allows
  2 setups in parallel.
- ~50 GB free disk (task images are ~2.4 GB each + builds + logs).

### Accounts / keys
- **NVIDIA API key** (`nvapi-...`) with access to:
  - `nvidia/nemotron-3-super-120b-a12b`
  - `nvidia/nemotron-3-ultra-550b-a55b`
  - (optional) `nvidia/nemotron-3-embed-1b` for embeddings
- **40 RPM rate limit** on the key → run at most **2 setups in parallel**.
- Internet access to: `integrate.api.nvidia.com`, `huggingface.co` (task JSONs), GitHub
  (codex npm package inside sandboxes), `registry-1.docker.io` (image layers).

### Software (installed by the steps below)
- Python ≥ 3.10, Docker Engine, git, curl, node/npm (inside sandboxes, automatic).
- Two Python environments: one for MemoHarness (`.venv`), one for SForge (EdgeBench `.venv`).

---

## 3. Repository layout (what this runbook maintains)

```
MemoHarness/                          ← your fork (voltyyyyyy/MemoHarness)
├─ src/memoharness/harbor/loop.py     ← PATCHED: local-dataset mode + WS-off env
├─ harbor-tasks/borden_source_inversion/   ← the Harbor task wrapper
│   ├─ task.toml
│   ├─ instruction.md
│   ├─ environment/Dockerfile
│   └─ tests/test.sh
├─ monitoring/api_log_proxy.py        ← logging + translation proxy
├─ setups/generate_setups.py          ← stamps out the 4 configs + bundle copies
├─ setups/setup-{1..4}/               ← generated (config + private harness bundle)
├─ run_matrix.sh                      ← the sweep launcher
├─ logs/api/                          ← per-setup API traces (generated)
├─ logs/sweep/                        ← per-setup run logs (generated)
├─ jobs/<run_id>/                     ← Harbor outputs (generated)
└─ artifacts/<run_id>/                ← banks, controller calls (generated)

EdgeBench/                            ← ByteDance-Seed/EdgeBench clone (SForge)
└─ .venv/  tasks/  logs/borden-pull.log   ← sforge env, task JSONs, pulled images
```

---

## 4. Setup steps

### 4.1 Provision a machine

**Option A — local Linux desktop** (recommended if available): install Docker Engine,
then everything else is just pip.

**Option B — cloud VM**: Hetzner CX52-class (16 vCPU / 32 GB / 240 GB, Ubuntu 24.04),
~€0.05/h; power off between sweeps and snapshot the warm disk.

**Option C — Windows + WSL2** (this runbook was validated on this):
- Install WSL2 + Ubuntu, and **Docker Engine inside WSL2** (not Docker Desktop) if you want
  zero-friction iptables; Docker Desktop works too but run SForge/agents from WSL.
- The **controller codex CLI runs inside WSL** — see §4.5 for its configuration.

### 4.2 Clone repos

```bash
git clone https://github.com/voltyyyyyy/MemoHarness.git
git clone https://github.com/ByteDance-Seed/EdgeBench.git
```

### 4.3 MemoHarness Python environment

```bash
cd MemoHarness
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev,harbor]"   # Windows: .venv/Scripts/... ; Linux: .venv/bin/...
# PATH must expose the venv's scripts so the loop can spawn `harbor`:
export PATH="$PWD/.venv/Scripts:$PATH"                    # (Linux: .venv/bin)
```

Verify: `.venv/Scripts/harbor --version` → `0.21.0` (or newer; CLI probing is automatic).

### 4.4 EdgeBench/SForge environment + borden images

```bash
cd EdgeBench
python -m venv .venv
.venv/Scripts/python -m pip install sforge
.venv/Scripts/sforge fetch-tasks edgebench        # downloads task JSONs into tasks/
.venv/Scripts/sforge pull --task borden_source_inversion --registry seededge
```

This pulls (retags) the two images the Harbor task builds on:

- `edgebench.work.borden_source_inversion:f389fcf94240` (workspace at `/home/workspace/borden_inverse`)
- `edgebench.judge.borden_source_inversion:cc54d4fd7006` (scorer at `/opt/borden_scoring`)

> The judge image tag can change upstream — re-check `tasks/borden_source_inversion.json`
> (`work.image_tag`, `judge.image_tag`) and update `environment/Dockerfile` accordingly.

### 4.5 Controller codex CLI (host side)

The outer loop shells out to `codex exec` (via `controller_command: codex`). On Windows it
runs **inside WSL** (`local_cli.py` prefers WSL automatically). Configure it:

```bash
# inside WSL:
wsl bash -lc '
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
  printf "{\"OPENAI_API_KEY\":\"<NVAPI_KEY>\"}" > ~/.codex/auth.json
  chmod 600 ~/.codex/auth.json
'
```

Key facts learned the hard way:

- **`<WINDOWS_HOST_IP>`** = the WSL default gateway: `ip route | grep default | awk '{print $3}'`
  (e.g. `172.27.176.1`). `localhost` from WSL→Windows is unreliable; use the gateway IP.
- **Base URL must end in `/v1`** (`http://<ip>:8091/v1`), otherwise codex calls `/responses`
  instead of `/v1/responses`.
- **The key must reach the WSL process.** `~/.profile` / `~/.bashrc` exports are NOT reliable
  for `bash -lc` invocations. Use WSLENV instead — in every shell that launches the matrix:

```bash
export NVIDIA_API_KEY="nvapi-..."
export OPENAI_API_KEY="$NVIDIA_API_KEY"
export ANTHROPIC_AUTH_TOKEN="$NVIDIA_API_KEY"
export WSLENV="${WSLENV:+$WSLENV:}OPENAI_API_KEY"
```

- `run_matrix.sh` does all of the above automatically; you only need `NVIDIA_API_KEY`.
- `run_matrix.sh` also rewrites `model = ...` in the WSL config per setup (outer tier).

### 4.6 The logging proxy

`monitoring/api_log_proxy.py` — stdlib-only (no pip deps). Start one per setup:

```bash
.venv/Scripts/python monitoring/api_log_proxy.py \
  --port 8091 --setup setup-4 \
  --openai-target https://integrate.api.nvidia.com/v1 \
  --anthropic-target https://integrate.api.nvidia.com/anthropic \
  --log-dir logs/api
```

What it does:

1. **Logs everything**: every exchange → `logs/api/<setup>.jsonl` (request + response
   bodies, model, status, latency). Raw upstream streams (incl. `reasoning_content`) are
   tee'd to `logs/api/<setup>.raw/<ts>.sse` (HTTP) / `.ws` (WebSocket).
2. **Translates `/v1/responses` → upstream `/v1/chat/completions`** and back (both
   non-stream JSON and SSE streaming; event shapes match codex 0.147's parser:
   `output_item.added/done` use the **`item`** field, argument deltas use
   `custom_tool_call_input.delta`).
3. **Speaks WebSocket** for `/v1/responses` (handshake, bare-JSON text frames, ping/pong,
   close frame) — required because the sandbox codex uses the WS transport regardless of
   `supports_websockets = false`.
4. Passes through `/v1/chat/completions`, `/v1/models`, `/v1/embeddings`, `/v1/messages`.

The agent in the sandbox reaches it at `http://host.docker.internal:<port>/v1`
(Docker Desktop provides host.docker.internal).

> Windows note: kill stale proxy processes by PID, not pkill:
> `netstat -ano | grep ":8091" | grep LISTEN` → `taskkill //PID <pid> //F`

### 4.7 The borden Harbor task (already in the repo)

`harbor-tasks/borden_source_inversion/`:

| File | Purpose |
|---|---|
| `task.toml` | schema 1.4; verifier timeout 900 s; agent timeout 1800 s |
| `instruction.md` | the EdgeBench borden agent query (from the task JSON) |
| `environment/Dockerfile` | `FROM` the work image, `COPY --from=<judge image> /opt/borden_scoring`, pre-create `/logs/{verifier,agent}` owned by `agent`, `WORKDIR /home/workspace/borden_inverse` |
| `tests/test.sh` | runs `evaluate.py` against the workspace, extracts `total_score` from `score.json`, normalizes to [0,1] → writes `/logs/verifier/reward.txt` |

Sanity check (validates judge + reward plumbing without the agent):

```bash
docker build -t borden-env-smoke -f harbor-tasks/borden_source_inversion/environment/Dockerfile harbor-tasks/borden_source_inversion
docker run --rm -v "$PWD/harbor-tasks/borden_source_inversion/tests:/tests:ro" borden-env-smoke \
  bash -c "cd /home/workspace/borden_inverse && bash /tests/test.sh && cat /logs/verifier/reward.txt"
# expect: 0.07012   (baseline answer scores 7.012/100)
```

### 4.8 MemoHarness loop patch (already applied)

Two changes in `src/memoharness/harbor/loop.py`:

1. **Local dataset mode** — `dataset: "borden@local"` resolves tasks from
   `./harbor-tasks/` (dirs containing `task.toml`) and `_run_harbor` uses
   `harbor run --path <task dir>` instead of `-d <registry dataset>`.
2. **Force HTTP (no websocket) for the sandbox codex** — sets
   `MEMOHARNESS_CODEX_SUPPORTS_WEBSOCKETS=0` in the runtime env (harmless: the proxy
   now supports WebSocket anyway, but HTTP is the simpler path).

### 4.9 Generate the 4 setups

```bash
.venv/Scripts/python setups/generate_setups.py
```

Produces `setups/setup-{1..4}/`:

- `experiment.json` — per-setup wiring: `active_model` (inner), `controller_model` +
  `controller_env.ANTHROPIC_MODEL` (outer), proxy port, `wire_api: "responses"`,
  NVIDIA provider (`api_key_env: NVIDIA_API_KEY`), local dataset, 10 iterations,
  agent timeout 1800 s, verifier 1200 s, canary OFF, `--env docker`, no Daytona keys,
  `controller_timeout_seconds: 1800`.
- `harness_codex/` — a private copy of the harness bundle per setup (the outer loop
  rewrites it; never share one bundle between concurrent setups).

### 4.10 One-iteration smoke test (before spending 8 h)

```bash
export NVIDIA_API_KEY="nvapi-..." ANTHROPIC_AUTH_TOKEN="$NVIDIA_API_KEY" \
       OPENAI_API_KEY="$NVIDIA_API_KEY" WSLENV="${WSLENV:+$WSLENV:}OPENAI_API_KEY"
export PATH="$PWD/.venv/Scripts:$PATH"

# start the proxy for setup-4, then:
timeout 2700 .venv/Scripts/python -m memoharness.harbor.loop \
  --config setups/setup-4/experiment.json --iterations 1
```

Expected signs of success:

```
Iteration 1: 1 cases — mean reward 0.070 — total tokens <n>
Bank now has 1 entries.
```

and `logs/api/setup-4.jsonl` shows `websocket 200` exchanges from the sandbox +
`http_sse 200` from the controller. `find jobs/borden-setup-4 -name result.json`
should show `"reward": 0.0702`.

---

## 5. Running the matrix

```bash
cd MemoHarness
export NVIDIA_API_KEY="nvapi-..."
bash run_matrix.sh            # setups (1,2) in parallel, then (3,4); 8h budget each
bash run_matrix.sh 1          # single setup, one at a time
bash run_matrix.sh --dry-run  # print the plan only
```

Behavior:

- Builds the 4 setups (idempotent), starts one proxy per setup, syncs the outer model
  into the WSL codex config, runs `memoharness --config setups/setup-N/experiment.json`
  with a `MATRIX_BUDGET_SEC` wall-clock cap (default 28800 s = 8 h), batches pairs to
  respect the 40 RPM limit.
- Run logs → `logs/sweep/setup-N.out`; API traces → `logs/api/setup-N.jsonl`;
  banks → `artifacts/borden-setup-N/bank.pkl`; controller calls →
  `artifacts/borden-setup-N/controller/`.

Per-setup time budget: 10 iterations × (~6 min agent + ~30-40 min controller) ≈ **6–8 h**.
Two parallel waves ≈ ~16 h wall-clock for all four setups.

---

## 6. Monitoring

| What | Where |
|---|---|
| Live progress | `tail -f logs/sweep/setup-N.out` |
| Per-iteration rewards | `grep "mean reward" logs/sweep/setup-N.out` |
| API exchanges (per setup) | `logs/api/setup-N.jsonl` (one JSON per line) |
| Raw model streams (reasoning) | `logs/api/setup-N.raw/*.sse` / `*.ws` |
| Controller transcripts | `artifacts/borden-setup-N/controller/call-*.output.log` |
| Trial results | `jobs/borden-setup-N/iter-XX/*/result.json` |
| Sandbox agent streams | `jobs/borden-setup-N/iter-XX/*/agent/codex.txt` |

Summarize a run:

```bash
grep -E "Iteration [0-9]+:|Bank now" logs/sweep/setup-N.out
python - <<'PY'
import json
for line in open('logs/api/setup-4.jsonl'):
    d = json.loads(line)
    if d.get('event') == 'exchange' and d.get('resp', {}).get('_translated_stream'):
        print(d['ts'], d['transport'], d['status'], '| tokens in upstream:', (d.get('upstream_chat_resp') or {}).get('chunks'))
PY
```

---

## 7. Results

- **Bank** per setup: `artifacts/borden-setup-N/bank.pkl` (per-case entries, global
  patterns, distilled lessons) + `bank.pkl.json` (human-readable).
- **Best-harness selection** is logged at the end of each run (`Selected primary best
  harness ...`), with the bundle archived under `artifacts/borden-setup-N/harness/`.
- **Comparison across setups**: compare per-iteration `mean reward` curves from the four
  `logs/sweep/setup-N.out` files; use the API traces to attribute behavior to the model
  (e.g. reasoning depth, tool-call patterns, token spend).

Cost guidance (approx): cheap models (super) ≈ $5-15 per 12 h cell; ultra ≈ 2-4× more;
compute ≈ €0.05/h on a Hetzner-class VM, or free on a home desktop.

---

## 8. Troubleshooting (verified fixes)

| Symptom | Cause | Fix |
|---|---|---|
| `WinError 2` on `harbor run` | `harbor` not on PATH for subprocess | `export PATH="$PWD/.venv/Scripts:$PATH"` |
| Sandbox agent: `failed to connect to websocket ... /v1/responses` | sandbox codex always uses WS | Proxy handles WS (already built in); verify the proxy is running on the port |
| Proxy answers old behavior (404 not proxied) | stale proxy process still bound | Kill by PID (`netstat -ano` + `taskkill //PID`), restart |
| Controller: `Missing environment variable: OPENAI_API_KEY` | key not propagated into WSL | `export WSLENV=...OPENAI_API_KEY` + `OPENAI_API_KEY` in the launching shell |
| Controller: connects to `api.openai.com` | WSL codex config missing/unset | Write `~/.codex/config.toml` per §4.5 with `base_url = http://<gateway-ip>:<port>/v1` |
| Controller: `/responses` 404 | base_url missing `/v1` | End base_url with `/v1` |
| `wire_api = "chat" is no longer supported` | codex ≥ 0.147 removed chat wire | Use `wire_api = "responses"`; the proxy translates to chat for NVIDIA |
| codex hangs after streaming completes (WS) | missing WS close frame | Proxy sends close frame (already built in) |
| Trial 400 `model field is required` | request without model reached NVIDIA | The WS upgrade was being translated as an empty request — fixed by proper WS handling; otherwise ensure the sandbox config.toml/provider passes the model |
| `OutputTextDelta without active item` | `output_item.added` payload uses `output` field; codex expects `item` | Proxy emits `item` (already fixed) |
| Controller call takes > 30 min | 120B/550B reasoning model + large prompt | `controller_timeout_seconds: 1800` caps each attempt; reduce `iterations` to 5 if needed |
| Rate-limit 429s | 40 RPM key | Never run more than 2 setups in parallel |

---

## 9. Environment facts that must be re-derived per machine

- WSL→Windows host IP (controller base_url): `wsl bash -lc 'ip route' | grep default | awk '{print $3}'`
- Docker host reachability from sandboxes: `host.docker.internal` (Docker Desktop) or the
  bridge gateway IP (Linux Docker Engine).
- NVIDIA model IDs: `nvidia/nemotron-3-super-120b-a12b`, `nvidia/nemotron-3-ultra-550b-a55b`.
- EdgeBench image tags: re-read from `EdgeBench/tasks/borden_source_inversion.json` and
  keep `environment/Dockerfile` in sync.
- NVIDIA API: OpenAI-compatible at `https://integrate.api.nvidia.com/v1`,
  Anthropic-compatible at `https://integrate.api.nvidia.com/anthropic`.
- **Rotate the API key** after any setup session that shared it in chat logs.
