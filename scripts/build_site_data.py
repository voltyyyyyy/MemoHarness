#!/usr/bin/env python3
"""Build the observability-site dataset from MemoHarness run artifacts.

Reads: artifacts/borden-setup-N/{bank.json,harness/iter-NN.bundle,controller/},
       logs/api/setup-N.jsonl, logs/sweep/setup-N.out
Writes: results/site/js/data.js  (window.EXPERIMENT = {...})
Re-runnable: run again after setup-4 round-2 to include it (key setup-4-r2).
"""
import json, io, os, re, glob, difflib, sys, datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "results", "site", "js", "data.js")

HARNESS_FILES = [
    ("AGENTS.override.md", "AGENTS.override.md"),
    ("policy.json", "policy.json"),
    (".memoharness/memory.md", "memory.md"),
    (".memoharness/playbook.md", "playbook.md"),
]
FILE_LABELS = {
    "AGENTS.override.md": "Agent behavior overrides",
    "policy.json": "Tool policy",
    ".memoharness/memory.md": "Persistent memory",
    ".memoharness/playbook.md": "Playbook",
}
MODELS = {
    "nvidia/nemotron-3-super-120b-a12b": "Nemotron 3 Super 120B",
    "nvidia/nemotron-3-ultra-550b-a55b": "Nemotron 3 Ultra 550B",
}

def read_json(p):
    try:
        with io.open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None

def truncate(s, n):
    s = s or ""
    return s if len(s) <= n else s[:n] + f"… [truncated {len(s)-n} chars]"

def diff_lines(a, b, n=2):
    """Unified-diff trimmed to changed lines with context; cap output."""
    if a == b:
        return []
    out = []
    for line in difflib.unified_diff(
        (a or "").splitlines(), (b or "").splitlines(), lineterm="", n=n
    ):
        if line.startswith(("---", "+++", "@@")):
            continue
        out.append(line[:400])
    return out[:400]

def load_iteration_data(setup_dir):
    """Load bank + harness snapshots + per-iteration diffs."""
    bank = read_json(os.path.join(setup_dir, "bank.json"))
    if not bank:
        return None, None, None
    entries = sorted(bank["entries"], key=lambda e: e["iteration"])
    snapshots = {}   # iter -> {file -> content}
    diffs = {}       # iter -> {file -> [diff lines]}
    for e in entries:
        it = e["iteration"]
        bdir = os.path.join(setup_dir, "harness", f"iter-{it:02d}.bundle")
        snaps = {}
        if os.path.isdir(bdir):
            for rel, _label in HARNESS_FILES:
                p = os.path.join(bdir, rel)
                if os.path.isfile(p):
                    try:
                        with io.open(p, encoding="utf-8") as fh:
                            snaps[rel] = fh.read()
                    except Exception:
                        snaps[rel] = None
        snapshots[it] = snaps
        prev = snapshots.get(it - 1, {})
        d = {}
        for rel in snaps:
            if rel in prev and prev[rel] is not None:
                lines = diff_lines(prev[rel], snaps[rel])
                if lines:
                    d[rel] = lines
        diffs[it] = d
    return entries, snapshots, diffs

def load_controller_calls(setup_dir):
    calls = []
    for p in sorted(glob.glob(os.path.join(setup_dir, "controller", "call-*.command.json"))):
        c = read_json(p)
        if not c:
            continue
        cid = c.get("call_id", os.path.basename(p))
        base = p[:-len(".command.json")]
        prompt = ""
        ptxt = base + ".prompt.txt"
        if os.path.isfile(ptxt):
            with io.open(ptxt, encoding="utf-8") as fh:
                prompt = fh.read()
        outlog = ""
        olog = base + ".output.log"
        if os.path.isfile(olog):
            with io.open(olog, encoding="utf-8", errors="replace") as fh:
                outlog = fh.read()
        m = re.search(r"Iteration\s+(\d+)", prompt)
        it = int(m.group(1)) if m else None
        # decision = what the controller produced (last section of output log)
        decision = outlog[-2500:] if outlog else ""
        try:
            t_epoch = datetime.datetime.fromisoformat(c["started_at"]).timestamp()
        except Exception:
            t_epoch = None
        calls.append({
            "id": cid, "iteration": it, "t": t_epoch,
            "started_at": c.get("started_at"), "elapsed_s": c.get("elapsed_seconds"),
            "returncode": c.get("returncode"),
            "prompt_head": truncate(prompt, 900),
            "decision_tail": truncate(decision, 900),
        })
    return sorted(calls, key=lambda c: c["started_at"] or "")

def load_api_health(api_log, window_s=600):
    """10-min buckets: exchanges, 429s, latency, model mix, tool names."""
    buckets = {}
    if not os.path.isfile(api_log):
        return []
    with io.open(api_log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            ts = d.get("ts")
            if not ts:
                continue
            try:
                t = datetime.datetime.fromisoformat(ts)
            except Exception:
                continue
            bucket = int(t.timestamp() // window_s) * window_s
            b = buckets.setdefault(bucket, {
                "ts": bucket, "t": bucket, "exchanges": 0, "n429": 0, "lat_sum": 0.0,
                "n_lat": 0, "models": {}, "tools": {}, "statuses": {},
            })
            b["exchanges"] += 1
            st = d.get("status")
            b["statuses"][str(st)] = b["statuses"].get(str(st), 0) + 1
            if st == 429:
                b["n429"] += 1
            lat = d.get("latency_ms") or 0
            if lat:
                b["lat_sum"] += lat
                b["n_lat"] += 1
            md = d.get("model")
            if md:
                b["models"][MODELS.get(md, md)] = b["models"].get(MODELS.get(md, md), 0) + 1
            req = d.get("upstream_chat_req") or d.get("req") or {}
            msgs = req.get("messages") if isinstance(req, dict) else None
            if isinstance(msgs, list):
                for m in msgs:
                    tcs = (m or {}).get("tool_calls")
                    if isinstance(tcs, list):
                        for tc in tcs:
                            name = (tc or {}).get("function", {}).get("name")
                            if name:
                                b["tools"][name] = b["tools"].get(name, 0) + 1
    out = []
    for k in sorted(buckets):
        b = buckets[k]
        b["latency_avg_ms"] = round(b["lat_sum"] / b["n_lat"]) if b["n_lat"] else None
        b.pop("lat_sum"); b.pop("n_lat")
        b["ts"] = datetime.datetime.fromtimestamp(b["ts"], datetime.timezone.utc).strftime("%m-%d %H:%M")
        out.append(b)
    return out

def main():
    setups = {}
    for n in (1, 2, 3, 4):
        sdir = os.path.join(REPO, "artifacts", f"borden-setup-{n}")
        if not os.path.isdir(sdir):
            print("skip setup", n, "(no artifacts dir)")
            continue
        entries, snapshots, diffs = load_iteration_data(sdir)
        if entries is None:
            print("skip setup", n, "(no bank)")
            continue
        calls = load_controller_calls(sdir)
        health = load_api_health(os.path.join(REPO, "logs", "api", f"setup-{n}.jsonl"))
        iters = []
        for e in entries:
            it = e["iteration"]
            traj = e.get("trajectory") or {}
            tools = traj.get("tools_invoked") or []
            # collapse consecutive duplicate tool names
            collapsed = []
            for t in tools:
                if not collapsed or collapsed[-1][0] != t:
                    collapsed.append([t, 1])
                else:
                    collapsed[-1][1] += 1
            diag = e.get("diagnosis") or {}
            iters.append({
                "n": it,
                "reward": e.get("primary_reward"),
                "delta": e.get("delta_from_prev"),
                "cost": e.get("cost_actual"),
                "llm_calls": traj.get("num_llm_calls"),
                "tokens": traj.get("total_tokens"),
                "tools": collapsed[:60],
                "diag_success": diag.get("success"),
                "diag": truncate(str(diag.get("analysis") or diag), 700),
                "controller": [c for c in calls if c["iteration"] == it],
                "harness_changed": sorted(diffs.get(it, {}).keys()),
                "harness_diff": {rel: lines for rel, lines in diffs.get(it, {}).items()},
            })
        setups[f"setup-{n}"] = {
            "inner": "ultra" if n in (1, 3) else "super",
            "outer": "super" if n in (1, 2) else "ultra",
            "iterations": iters,
            "controller_calls": calls,
            "health": health,
        }
        print(f"setup-{n}: {len(iters)} iters, {len(calls)} controller calls, {len(health)} buckets")

    # round-2 (clean setup-4) if present
    r2dir = os.path.join(REPO, "artifacts", "borden-setup-4")
    r1dirs = sorted(glob.glob(os.path.join(REPO, "artifacts", "borden-setup-4-round1-*")))
    if r1dirs and os.path.isdir(r2dir):
        entries, snapshots, diffs = load_iteration_data(r2dir)
        if entries:
            calls = load_controller_calls(r2dir)
            health = load_api_health(os.path.join(REPO, "logs", "api", f"setup-4.jsonl"))
            iters = []
            for e in entries:
                it = e["iteration"]
                traj = e.get("trajectory") or {}
                tools = traj.get("tools_invoked") or []
                collapsed = []
                for t in tools:
                    if not collapsed or collapsed[-1][0] != t:
                        collapsed.append([t, 1])
                    else:
                        collapsed[-1][1] += 1
                diag = e.get("diagnosis") or {}
                iters.append({
                    "n": it, "reward": e.get("primary_reward"), "delta": e.get("delta_from_prev"),
                    "cost": e.get("cost_actual"), "llm_calls": traj.get("num_llm_calls"),
                    "tokens": traj.get("total_tokens"), "tools": collapsed[:60],
                    "diag_success": diag.get("success"),
                    "diag": truncate(str(diag.get("analysis") or diag), 700),
                    "controller": [c for c in calls if c["iteration"] == it],
                    "harness_changed": sorted(diffs.get(it, {}).keys()),
                    "harness_diff": {rel: lines for rel, lines in diffs.get(it, {}).items()},
                })
            setups["setup-4-r2"] = {
                "inner": "super", "outer": "super", "round2": True,
                "iterations": iters, "controller_calls": calls, "health": health,
            }
            print("setup-4-r2:", len(iters), "iters")
    elif r1dirs:
        print("no round-2 bank yet (still running)")

    data = {
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "task": "borden_source_inversion",
        "baseline_reward": 0.07012,
        "models": MODELS,
        "file_labels": FILE_LABELS,
        "setups": setups,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with io.open(OUT, "w", encoding="utf-8") as fh:
        fh.write("// generated by scripts/build_site_data.py — do not edit\n")
        fh.write("window.EXPERIMENT = ")
        json.dump(data, fh, ensure_ascii=False)
        fh.write(";\n")
    print("wrote", OUT, os.path.getsize(OUT), "bytes")

if __name__ == "__main__":
    main()
