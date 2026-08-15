#!/usr/bin/env python3
"""Generate the 4 outer×inner setup configs + per-setup harness bundle copies.

Loads configs/experiment.json as the base and stamps out setups/<id>/:
  experiment.json   — setup-specific config (model wiring, ports, local borden dataset)
  harness_codex/    — private copy of the harness bundle (outer loop rewrites it)

Model tiers (NVIDIA API):
  super = nvidia/nemotron-3-super-120b-a12b   (120B A12B)
  ultra = nvidia/nemotron-3-ultra-550b-a55b   (550B A55B)

Usage:
  python setups/generate_setups.py
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BASE_CFG = REPO / "configs" / "experiment.json"
BUNDLE_SRC = REPO / "configs" / "harness_codex"
OUT_ROOT = REPO / "setups"

SUPER = "nvidia/nemotron-3-super-120b-a12b"
ULTRA = "nvidia/nemotron-3-ultra-550b-a55b"

SETUPS = [
    # id          inner(agent)  outer(controller)  proxy port
    ("setup-1",   "nemotron-ultra", "nemotron-super", 8088),  # outer super / inner ultra
    ("setup-2",   "nemotron-super", "nemotron-ultra", 8089),  # outer ultra / inner super
    ("setup-3",   "nemotron-ultra", "nemotron-ultra", 8090),  # ultra / ultra
    ("setup-4",   "nemotron-super", "nemotron-super", 8091),  # super / super
]

MODEL_ID = {"nemotron-super": SUPER, "nemotron-ultra": ULTRA}


def make_controller_env(outer: str, port: int) -> dict:
    env = {
        # Key injected by run_matrix.sh via ANTHROPIC_AUTH_TOKEN (shell env merge).
        "ANTHROPIC_AUTH_TOKEN": "",
        "ANTHROPIC_BASE_URL": f"http://localhost:{port}",  # proxy; controller runs on host
        "ANTHROPIC_MODEL": outer,
        "ANTHROPIC_DEFAULT_OPUS_MODEL": outer,
        "ANTHROPIC_DEFAULT_SONNET_MODEL": outer,
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": outer,
        "CLAUDE_CODE_SUBAGENT_MODEL": outer,
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    }
    return env


def build_config(setup_id: str, inner_key: str, outer_key: str, port: int) -> dict:
    inner = MODEL_ID[inner_key]
    outer = MODEL_ID[outer_key]
    cfg = json.loads(BASE_CFG.read_text(encoding="utf-8"))

    # --- provider: NVIDIA via the per-setup logging proxy --------------------
    cfg["providers"]["nvidia"] = {
        "client": "openai",
        "api_key_env": "NVIDIA_API_KEY",          # resolved from the shell env
        # agent (codex in the sandbox) reaches the host proxy via docker networking
        "api_base": f"http://host.docker.internal:{port}/v1",
        "wire_api": "responses",               # current Codex CLIs only speak Responses API
        "codex_provider_name": "memoharness_nvidia",
    }

    # --- model registry --------------------------------------------------------
    cfg["models"]["nemotron-super"] = {
        "provider": "nvidia",
        "name": SUPER,
        "diagnostics_model": SUPER,
        "controller_model": SUPER,
    }
    cfg["models"]["nemotron-ultra"] = {
        "provider": "nvidia",
        "name": ULTRA,
        "diagnostics_model": ULTRA,
        "controller_model": ULTRA,
    }
    cfg["active_model"] = inner_key

    # --- harness (outer-loop knobs) --------------------------------------------
    cfg["harness"]["controller_model"] = outer
    cfg["harness"]["controller_env"] = make_controller_env(outer, port)
    cfg["harness"]["controller_canary_enabled"] = False   # no terminal-bench canary tasks
    cfg["harness"]["controller_timeout_seconds"] = 1800.0  # cap each codex exec attempt (~30 min)
    cfg["harness"]["controller_recent_iterations"] = 2
    cfg["harness"]["judge_model"] = SUPER                 # unused by borden's deterministic verifier
    # Point the controller at THIS setup's private bundle copy — concurrent
    # setups must never share one edit target (configs/harness_codex).
    cfg["harness"]["codex_bundle_path"] = f"setups/{setup_id}/harness_codex"

    # --- experiment (local borden dataset, 8h budget per config) --------------
    exp = cfg["experiment"]
    exp.update({
        "dataset": "borden@local",
        "run_id": f"borden-{setup_id}",
        "iterations": 10,
        "harness_path": f"setups/{setup_id}/harness_codex",
        "bank_dir": "artifacts",
        "jobs_dir": "jobs",
        "train_split": 1.0,
        "train_task_limit": 1,
        "n_concurrent": 1,
        "eval_after_train": False,
        "eval_only": False,
        "harbor_agent_timeout_seconds": 1800.0,   # 30 min agent per iteration → ~8h/10 iters
        "verifier_timeout_seconds": 1200.0,
        "disable_harbor_verifier_retry": False,
        "distill_every": 2,
        "min_consecutive_failures": 2,
        "extra_harbor_args": ["--env", "docker"],  # local docker env, no Daytona
        "daytona": {
            "api_keys": [],
            "per_key_concurrency": 1,
            "max_tasks_per_shard": 1,
            "allow_retries": False,
            "stop_on_timeout_per_task": True,
            "shard_timeout_seconds": 3600.0,
            "key_cooldown_seconds": 0,
        },
    })
    return cfg


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    for setup_id, inner, outer, port in SETUPS:
        out = OUT_ROOT / setup_id
        out.mkdir(parents=True, exist_ok=True)
        bundle_dst = out / "harness_codex"
        if bundle_dst.exists():
            shutil.rmtree(bundle_dst)
        shutil.copytree(BUNDLE_SRC, bundle_dst)
        cfg = build_config(setup_id, inner, outer, port)
        (out / "experiment.json").write_text(
            json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"{setup_id}: inner={inner} outer={outer} port={port} -> {out}")


if __name__ == "__main__":
    main()
