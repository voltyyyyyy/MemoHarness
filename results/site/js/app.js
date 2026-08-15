/* MemoHarness Run Observatory — app logic (vanilla JS, no deps) */
"use strict";
const EX = window.EXPERIMENT;
const S = EX.setups;
const MODEL_COLOR = { "Nemotron 3 Super 120B": "#22d3ee", "Nemotron 3 Ultra 550B": "#a78bfa" };
const MODEL_SHORT = { "Nemotron 3 Super 120B": "super", "Nemotron 3 Ultra 550B": "ultra" };
const TOOL_COLOR = {
  exec_command: "#fbbf24", bash: "#fbbf24", read: "#22d3ee", read_file: "#22d3ee",
  write: "#34d399", write_file: "#34d399", edit: "#60a5fa", web_search: "#a78bfa",
  web: "#a78bfa", apply_patch: "#60a5fa", grep: "#22d3ee", ls: "#22d3ee", rg: "#22d3ee",
};
const QUALITY = {
  "setup-1": { status: "done", cls: "st-done", note: "Clean run — flat at baseline" },
  "setup-2": { status: "done", cls: "st-done", note: "Peak 0.123 @ iter 5; iters 2, 6, 8–10 corrupted (429 / self-kill)" },
  "setup-3": { status: "done", cls: "st-done", note: "Iters 1–2 dual-loop incident; 3–10 clean" },
  "setup-4": { status: "round 1", cls: "st-bad", note: "Iters 1–7 rate-limit casualties; controller ran ULTRA (watcher dead)" },
  "setup-4-r2": { status: "round 2", cls: "st-running", note: "Clean re-run (throttled, watcher verified)" },
};

/* ---------- helpers ---------- */
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n, d = 3) => (n === null || n === undefined || isNaN(n) ? "—" : Number(n).toFixed(d));
const fmtInt = (n) => (n === null || n === undefined ? "—" : Number(n).toLocaleString());
const modelName = (key) => (key === "super" ? "Nemotron 3 Super 120B" : key === "ultra" ? "Nemotron 3 Ultra 550B" : key);
const modelChip = (m) => `<span class="mchip" style="border-color:${MODEL_COLOR[modelName(m)]}55;color:${MODEL_COLOR[modelName(m)]}">${esc(MODEL_SHORT[modelName(m)] || m)}</span>`;
const fmtDur = (s) => { if (s === null || s === undefined) return "—"; s = Math.round(s); if (s < 60) return s + "s"; if (s < 3600) return Math.floor(s / 60) + "m " + (s % 60) + "s"; return Math.floor(s / 3600) + "h " + Math.floor((s % 3600) / 60) + "m"; };
const fmtClock = (t) => (t ? new Date(t * 1000).toISOString().slice(11, 16) + "Z" : "—");
const allIters = (sid) => S[sid].iterations;
const bestReward = (sid) => Math.max(...allIters(sid).map((i) => i.reward ?? 0));
const lastReward = (sid) => { const a = allIters(sid); return a.length ? a[a.length - 1].reward : null; };

/* ---------- svg charts ---------- */
function svgRewardChart(w = 980, h = 260) {
  const iters = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
  const pad = { l: 44, r: 14, t: 14, b: 26 };
  const x = (i) => pad.l + ((i - 1) / 9) * (w - pad.l - pad.r);
  const yMax = 0.14, yMin = 0;
  const y = (v) => pad.t + (1 - (v - yMin) / (yMax - yMin)) * (h - pad.t - pad.b);
  let out = `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">`;
  // grid
  for (let g = 0; g <= 7; g++) { const v = (yMax / 7) * g, yy = y(v); out += `<line x1="${pad.l}" y1="${yy}" x2="${w - pad.r}" y2="${yy}" stroke="#1a2230" stroke-width="1"/><text x="${pad.l - 6}" y="${yy + 3}" fill="#55617a" font-size="9" text-anchor="end">${fmt(v, 2)}</text>`; }
  // x labels
  iters.forEach((i) => out += `<text x="${x(i)}" y="${h - 8}" fill="#55617a" font-size="9" text-anchor="middle">iter ${i}</text>`);
  // baseline
  const by = y(EX.baseline_reward);
  out += `<line x1="${pad.l}" y1="${by}" x2="${w - pad.r}" y2="${by}" stroke="#55617a" stroke-width="1" stroke-dasharray="4 3"/><text x="${w - pad.r}" y="${by - 4}" fill="#55617a" font-size="9" text-anchor="end">baseline ${fmt(EX.baseline_reward)}</text>`;
  // series
  let legend = "";
  Object.keys(S).forEach((sid, idx) => {
    const pts = allIters(sid).map((i) => [x(i.n), y(i.reward ?? 0)]);
    const col = sid.includes("r2") ? "#e879f9" : ["#22d3ee", "#34d399", "#fbbf24", "#f87171"][idx % 4];
    if (!pts.length) return;
    const d = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1)).join(" ");
    out += `<path d="${d}" fill="none" stroke="${col}" stroke-width="2" ${sid.includes("r2") ? 'stroke-dasharray="5 3"' : ""} opacity=".92"/>`;
    pts.forEach((p, i) => { const v = allIters(sid)[i].reward; out += `<circle cx="${p[0]}" cy="${p[1]}" r="${sid.includes("r2") ? 2.5 : 3.2}" fill="${col}" opacity="${v > 0 ? 1 : 0.35}"><title>${sid} iter ${i + 1}: ${v}</title></circle>`; });
    legend += `<span><i class="sw" style="background:${col}"></i>${sid.replace("setup-", "setup ").replace("-r2", " (r2)")}</span>`;
  });
  out += `</svg>`;
  return `<div class="legend">${legend}</div><div class="chartbox">${out}</div>`;
}

function svgSparkline(vals, w = 250, h = 44, color = "#22d3ee") {
  if (!vals.length) return `<svg width="${w}" height="${h}"><text x="4" y="${h / 2}" fill="#55617a" font-size="9">no data</text></svg>`;
  const mx = Math.max(...vals, 0.001), mn = Math.min(...vals);
  const rng = mx - mn || 1;
  const pts = vals.map((v, i) => [(i / (vals.length - 1)) * (w - 4) + 2, h - 3 - ((v - mn) / rng) * (h - 8)]);
  const d = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1)).join(" ");
  return `<svg width="${w}" height="${h}">${vals.map((v, i) => `<rect x="${pts[i][0] - 0.6}" y="${pts[i][1]}" width="1.2" height="${h - 3 - pts[i][1]}" fill="${color}" opacity=".25"/>`).join("")}<path d="${d}" fill="none" stroke="${color}" stroke-width="1.6"/></svg>`;
}

function svgBars(items, w = 340, h = 90) {
  const mx = Math.max(...items.map((i) => i.v), 0.001);
  const bw = Math.max(6, (w - 20) / items.length - 3);
  return `<svg width="${w}" height="${h}">${items.map((it, i) => {
    const bh = Math.max(1, (it.v / mx) * (h - 18));
    const col = it.v === 0 ? "#3a4356" : it.bad ? "#f87171" : "#22d3ee";
    return `<rect x="${10 + i * (bw + 3)}" y="${h - 12 - bh}" width="${bw}" height="${bh}" fill="${col}" rx="1.5" opacity="${it.v === 0 ? 0.5 : 0.9}"><title>${it.label}: ${it.v}${it.sub ? " (" + it.sub + ")" : ""}</title></rect>`;
  }).join("")}</svg>`;
}

/* ---------- navigation ---------- */
let view = "overview", setupId = Object.keys(S)[0] || "setup-1";
function render() {
  const T = { overview: ["Overview", "Experiment-wide status"], setups: ["Setups & iterations", "Reward per iteration, agent activity, meta-agent calls"], evolution: ["Harness evolution", "What the meta-agent changed in the harness, iteration by iteration"], interactions: ["Interactions", "Agent & meta-agent activity over wall-clock time"], architecture: ["Architecture", "How the memo-harness loop works"] };
  $("#topbar").innerHTML = `<div style="display:flex;flex-direction:column;gap:2px"><div style="display:flex;gap:10px;align-items:center"><h1>${T[view][0]}</h1><span class="crumb">/ ${EX.task}</span></div><span class="dim" style="font-size:12px">${T[view][1]}</span></div>
    <span class="pill info"><span class="pdot"></span>baseline ${fmt(EX.baseline_reward)}</span>
    <span class="pill"><span class="pdot" style="background:#a78bfa"></span>ultra 550B</span>
    <span class="pill"><span class="pdot" style="background:#22d3ee"></span>super 120B</span>
    <span class="pill"><span class="pdot" style="background:#34d399"></span>data ${esc(EX.generated_at)}</span>`;
  const v = { overview: vOverview, setups: vSetups, evolution: vEvolution, interactions: vInteractions, architecture: vArchitecture }[view];
  $("#view").innerHTML = v();
  // bind actions on actual click (not at render time)
  $("#view").querySelectorAll("[data-act]").forEach((el) => el.addEventListener("click", () => act(el.dataset.act, el)));
  // refresh sidebar setup tabs + bind them too
  $("#setupTabs").innerHTML = setupTabs();
  $("#setupTabs").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => act(b.dataset.act, b)));
}
function act(spec, el) {
  const [a, b] = spec.split(":");
  if (a === "view") { view = b; render(); }
  if (a === "setup") { setupId = b; render(); }
  if (a === "iter") { selectIter(parseInt(b, 10)); }
  if (a === "diff-file") { document.querySelectorAll(".difftabs button").forEach((x) => x.classList.remove("active")); el.classList.add("active"); document.querySelectorAll(".diffview").forEach((x) => x.style.display = "none"); const t = document.getElementById("diff-" + b); if (t) t.style.display = "block"; }
}
function setupTabs() {
  return Object.keys(S).map((sid) => `<button data-act="setup:${sid}" class="${sid === setupId ? "active" : ""}">${sid.replace("setup-", "S").replace("-r2", "·r2")}</button>`).join("");
}
function setupHeader(sid) {
  const s = S[sid], q = QUALITY[sid] || { status: "done", cls: "st-done", note: "" };
  const it = allIters(sid);
  const total = it.reduce((a, i) => a + (i.reward ?? 0), 0);
  const nnz = it.filter((i) => i.reward > 0).length;
  return `<div class="panel"><div class="pb" style="display:flex;gap:22px;flex-wrap:wrap;align-items:center">
    <div><div class="sid mono" style="font-size:16px">${esc(sid)} <span class="badge ${q.cls.replace("st-", "") === "bad" ? "" : ""}" style="color:${q.cls === "st-done" ? "var(--green)" : q.cls === "st-running" ? "var(--cyan)" : q.cls === "st-bad" ? "var(--red)" : "var(--amber)"};border-color:currentColor">${q.status}</span></div>
    <div class="dim" style="font-size:12px;margin-top:4px">${esc(q.note)}</div></div>
    <div class="models">agent (inner) ${modelChip(s.inner)} <span class="arrow">→</span> task run <span class="arrow">→</span> verifier</div>
    <div class="models">meta-agent (outer) ${modelChip(s.outer)} <span class="arrow">→</span> harness rewrite</div>
    <div style="margin-left:auto;display:flex;gap:26px;text-align:center">
      <div><div class="kpi" style="padding:10px 16px"><div class="kl">best reward</div><div class="kv" style="font-size:20px">${fmt(bestReward(sid))}</div></div></div>
      <div><div class="kpi" style="padding:10px 16px"><div class="kl">last reward</div><div class="kv" style="font-size:20px">${fmt(lastReward(sid))}</div></div></div>
      <div><div class="kpi" style="padding:10px 16px"><div class="kl">valid iters</div><div class="kv" style="font-size:20px">${nnz}/${it.length}</div></div></div>
      <div><div class="kpi" style="padding:10px 16px"><div class="kl">sum reward</div><div class="kv" style="font-size:20px">${fmt(total)}</div></div></div>
    </div></div></div>`;
}

/* ---------- view: overview ---------- */
function vOverview() {
  let totEx = 0, tot429 = 0, totCalls = 0, totIters = 0;
  Object.values(S).forEach((s) => {
    s.health.forEach((b) => { totEx += b.exchanges; tot429 += b.n429; });
    totCalls += s.controller_calls.length; totIters += s.iterations.length;
  });
  const best = Math.max(...Object.keys(S).map((k) => bestReward(k)));
  const bestSid = Object.keys(S).find((k) => bestReward(k) === best);
  const cards = Object.keys(S).map((sid) => {
    const s = S[sid], q = QUALITY[sid] || {};
    const it = allIters(sid);
    const rewards = it.map((i) => i.reward ?? 0);
    return `<div class="scard" data-act="setup:${sid}">
      <div class="shead"><span class="sid">${esc(sid)}</span><span class="status ${q.cls || "st-done"}">${esc(q.status || "done")}</span></div>
      <div class="models">${modelChip(s.inner)} <span class="arrow">→</span> ${modelChip(s.outer)}</div>
      ${svgSparkline(rewards, 250, 44, sid.includes("r2") ? "#e879f9" : "#22d3ee")}
      <div class="mrow"><span>best <b>${fmt(bestReward(sid))}</b></span><span>last <b>${fmt(lastReward(sid))}</b></span><span>iters <b>${it.length}</b></span></div>
      <div class="mrow"><span>exchanges <b>${fmtInt(s.health.reduce((a, b) => a + b.exchanges, 0))}</b></span><span>429s <b style="color:${s.health.reduce((a, b) => a + b.n429, 0) ? "var(--red)" : "var(--green)"}">${fmtInt(s.health.reduce((a, b) => a + b.n429, 0))}</b></span></div>
    </div>`;
  }).join("");
  return `<div class="grid kpis">
    <div class="kpi" style="--kc:var(--cyan)"><div class="kl">setups</div><div class="kv">${Object.keys(S).length}</div><div class="ks">2×2 inner/outer matrix</div></div>
    <div class="kpi" style="--kc:var(--green)"><div class="kl">iterations</div><div class="kv">${totIters}</div><div class="ks">of 10 per setup</div></div>
    <div class="kpi" style="--kc:var(--amber)"><div class="kl">best reward</div><div class="kv">${fmt(best)}</div><div class="ks">${esc(bestSid || "")} — baseline ${fmt(EX.baseline_reward)}</div></div>
    <div class="kpi" style="--kc:var(--red)"><div class="kl">429s / exchanges</div><div class="kv" style="color:${tot429 ? "var(--red)" : "var(--green)"}">${fmtInt(tot429)} / ${fmtInt(totEx)}</div><div class="ks">rate-limit health</div></div>
    <div class="kpi" style="--kc:var(--purple)"><div class="kl">meta-agent calls</div><div class="kv">${totCalls}</div><div class="ks">harness rewrite attempts</div></div>
  </div>
  <div class="panel"><div class="ph"><span class="pt">Reward curves — 10 iterations</span><span class="psub">y: primary reward (0–1) · dashed = baseline answer score</span></div><div class="pb">${svgRewardChart()}</div></div>
  <div class="setupcards">${cards}</div>
  <div class="panel"><div class="ph"><span class="pt">Data quality — which iterations are trustworthy</span></div><div class="pb"><table class="tbl">
    <tr><th>setup</th><th>clean iters</th><th>corrupted</th><th>cause</th></tr>
    <tr><td>setup-1</td><td style="color:var(--green)">1–10</td><td>—</td><td class="dim">—</td></tr>
    <tr><td>setup-2</td><td style="color:var(--green)">1, 3–5, 7</td><td style="color:var(--red)">2, 6, 8–10</td><td class="dim">agent self-kill (2) · 429 starvation (6, 8–10)</td></tr>
    <tr><td>setup-3</td><td style="color:var(--green)">3–10</td><td style="color:var(--amber)">1–2</td><td class="dim">dual-loop incident</td></tr>
    <tr><td>setup-4 (r1)</td><td style="color:var(--green)">8–10*</td><td style="color:var(--red)">1–7</td><td class="dim">429 starvation · *controller ran wrong model (ultra)</td></tr>
    ${S["setup-4-r2"] ? `<tr><td style="color:var(--purple)">setup-4 (r2)</td><td style="color:var(--green)">${allIters("setup-4-r2").map((i) => i.n).join(", ")}</td><td>—</td><td class="dim">clean re-run (throttled)</td></tr>` : `<tr><td style="color:var(--purple)">setup-4 (r2)</td><td colspan="3" class="dim">clean re-run queued after round 1</td></tr>`}
  </table></div></div>`;
}

/* ---------- view: setups ---------- */
let selectedIter = null;
function selectIter(n) {
  selectedIter = (selectedIter === n ? null : n);
  document.querySelectorAll(".itrow").forEach((r) => r.classList.toggle("selected", r.dataset.it == n));
  const d = document.getElementById("iter-detail");
  d.innerHTML = selectedIter ? iterDetail(selectedIter) : `<div class="empty">select an iteration to inspect agent activity, meta-agent decision &amp; harness diff</div>`;
}
function iterDetail(n) {
  const s = S[setupId], it = allIters(setupId).find((i) => i.n === n);
  if (!it) return "";
  const tools = (it.tools || []).map(([t, c]) => `<span class="tchip" style="border-color:${(TOOL_COLOR[t] || "#55617a")}66"><b>${esc(t)}</b> ×${c}</span>`).join("") || `<span class="dim">no tool calls recorded</span>`;
  const calls = it.controller && it.controller.length ? it.controller.map((c) => `
    <div class="panel" style="margin-bottom:8px"><div class="pb" style="padding:10px 12px">
      <div class="kvrow"><span class="k">call</span><span>${esc(c.id)} · ${fmtDur(c.elapsed_s)} · started ${fmtClock(c.t)} · rc=${c.returncode ?? "—"}</span></div>
      <div class="kvrow" style="border-bottom:none"><span class="k">prompt (head)</span><span><pre class="code" style="max-height:130px">${esc(c.prompt_head)}</pre></span></div>
      <div class="kvrow" style="border-bottom:none"><span class="k">decision (tail)</span><span><pre class="code" style="max-height:130px">${esc(c.decision_tail)}</pre></span></div>
    </div></div>`) : `<div class="empty" style="padding:14px">no controller call recorded for this iteration</div>`;
  const changed = Object.keys(it.harness_diff || {});
  const diffHtml = changed.length ? changed.map((f) => {
    const lines = it.harness_diff[f];
    const maxShow = 60, show = lines.slice(0, maxShow);
    return `<div class="diffview" id="diff-${n}-${f.replace(/[^a-z0-9]+/gi, "-")}" style="${f !== changed[0] ? "display:none" : ""}">
      <div class="difflines">${show.map((l) => `<div class="dl ${l.startsWith("+") ? "add" : l.startsWith("-") ? "del" : "ctx"}">${esc(l) || " "}</div>`).join("")}${lines.length > maxShow ? `<div class="dl ctx">… ${lines.length - maxShow} more lines</div>` : ""}</div></div>`;
  }).join("") : `<div class="empty" style="padding:12px">no harness change this iteration</div>`;
  return `<div class="detail">
    <div class="panel"><div class="ph"><span class="pt">Agent activity — iteration ${n}</span></div><div class="pb">
      <div class="kvrow"><span class="k">reward</span><span class="mono" style="color:${it.reward > 0 ? "var(--green)" : "var(--red)"}">${fmt(it.reward)}</span> <span class="faint mono">Δ ${it.delta === null || it.delta === undefined ? "—" : (it.delta >= 0 ? "+" : "") + fmt(it.delta)}</span></div>
      <div class="kvrow"><span class="k">llm calls</span><span class="mono">${it.llm_calls ?? "—"}</span></div>
      <div class="kvrow"><span class="k">tokens</span><span class="mono">${fmtInt(it.tokens)}</span></div>
      <div class="kvrow"><span class="k">tools invoked</span><span>${tools}</span></div>
      <div class="kvrow" style="border-bottom:none"><span class="k">diagnosis</span><span class="mono" style="color:${it.diag_success ? "var(--green)" : "var(--amber)"}">${it.diag_success ? "success" : "failure"}</span></div>
      <pre class="code" style="margin-top:8px">${esc(it.diag)}</pre>
    </div></div>
    <div><div class="panel"><div class="ph"><span class="pt">Meta-agent (controller) — iteration ${n}</span><span class="psub">outer model: ${esc(MODEL_SHORT[modelName(S[setupId].outer)])}</span></div><div class="pb">${calls}</div></div></div>
    <div class="full"><div class="panel"><div class="ph"><span class="pt">Harness diff — iteration ${n}</span><span class="psub">what the meta-agent changed in the agent's harness</span></div><div class="pb">
      ${changed.length ? `<div class="difftabs">${changed.map((f) => `<button data-act="diff-file:${n}-${f.replace(/[^a-z0-9]+/gi, "-")}" class="${f === changed[0] ? "active" : ""}">${esc(EX.file_labels[f] || f)}</button>`).join("")}</div>` : ""}
      ${diffHtml}
    </div></div></div>
  </div>`;
}
function vSetups() {
  const s = S[setupId];
  const rows = allIters(setupId).map((it) => {
    const r = it.reward ?? 0;
    const col = r === 0 ? "#3a4356" : it.diag_success === false ? "#fbbf24" : "#22d3ee";
    const w = Math.max(2, (r / 0.14) * 100);
    const d = it.delta === null || it.delta === undefined ? "" : `<span class="delta-${it.delta > 0.0005 ? "up" : it.delta < -0.0005 ? "down" : "flat"}">${it.delta >= 0 ? "▲" : "▼"}${fmt(Math.abs(it.delta), 3)}</span>`;
    const changed = (it.harness_changed || []).map((f) => esc(EX.file_labels[f] || f).split(" ")[0]).join("+");
    return `<div class="itrow" data-act="iter:${it.n}" data-it="${it.n}">
      <div class="itnum">iter ${String(it.n).padStart(2, "0")}</div>
      <div class="barwrap"><div class="bar" style="width:${w}%;background:${col}"></div><span class="ival" style="color:${r > 0 ? "var(--txt)" : "var(--faint)"}">${fmt(r)}</span> <span style="font-size:11px">${d}</span></div>
      <div class="meta">${it.llm_calls ?? "—"} calls · ${changed ? "harness: " + changed : ""}</div>
    </div>`;
  }).join("");
  return setupHeader(setupId) + `
  <div class="panel"><div class="ph"><span class="pt">Iterations</span><span class="psub">click a row to open the full trace — agent tools, meta-agent prompt &amp; decision, harness diff</span></div>
    <div style="max-height:420px;overflow:auto">${rows}</div></div>
  <div id="iter-detail"><div class="empty">select an iteration to inspect agent activity, meta-agent decision &amp; harness diff</div></div>`;
}

/* ---------- view: harness evolution ---------- */
function vEvolution() {
  const s = S[setupId];
  const files = Object.keys(EX.file_labels);
  const perFile = {};
  files.forEach((f) => perFile[f] = []);
  allIters(setupId).forEach((it) => {
    Object.entries(it.harness_diff || {}).forEach(([f, lines]) => {
      const adds = lines.filter((l) => l.startsWith("+") && !l.startsWith("+++")).length;
      const dels = lines.filter((l) => l.startsWith("-") && !l.startsWith("---")).length;
      perFile[f].push({ n: it.n, adds, dels, lines });
    });
  });
  const sections = files.map((f) => {
    const ch = perFile[f];
    const label = EX.file_labels[f];
    if (!ch.length) return `<div class="panel"><div class="ph"><span class="pt">${esc(label)}</span><span class="psub">${esc(f)}</span></div><div class="pb"><div class="dim" style="font-size:12px">never changed across all 10 iterations</div></div></div>`;
    const totalA = ch.reduce((a, c) => a + c.adds, 0), totalD = ch.reduce((a, c) => a + c.dels, 0);
    const list = ch.map((c) => {
      const maxShow = 25, show = c.lines.slice(0, maxShow);
      return `<div style="margin-bottom:10px;border:1px solid var(--line);border-radius:8px;overflow:hidden">
        <div style="display:flex;gap:10px;align-items:center;padding:6px 10px;background:var(--panel2);font-family:var(--mono);font-size:11px">
          <span style="color:var(--cyan)">iter ${c.n}</span>
          <span style="color:var(--green)">+${c.adds}</span><span style="color:var(--red)">−${c.dels}</span>
          <span class="faint">${c.lines.length} diff lines</span></div>
        <div class="difflines" style="max-height:220px">${show.map((l) => `<div class="dl ${l.startsWith("+") ? "add" : l.startsWith("-") ? "del" : "ctx"}">${esc(l) || " "}</div>`).join("")}${c.lines.length > maxShow ? `<div class="dl ctx">… ${c.lines.length - maxShow} more</div>` : ""}</div></div>`;
    }).join("");
    return `<div class="panel"><div class="ph"><span class="pt">${esc(label)}</span><span class="psub">${esc(f)} · changed on ${ch.length} iteration(s) · +${totalA} / −${totalD} lines</span></div><div class="pb">${list}</div></div>`;
  }).join("");
  const changedIters = allIters(setupId).filter((i) => (i.harness_changed || []).length);
  const chips = allIters(setupId).map((i) => {
    const ch = i.harness_changed || [];
    return `<span class="tchip" style="${ch.length ? "border-color:var(--cyan);color:var(--cyan)" : ""}">iter ${i.n}${ch.length ? " ✎" + ch.length : ""}</span>`;
  }).join(" ");
  return setupHeader(setupId) + `
  <div class="panel"><div class="ph"><span class="pt">Change footprint per iteration</span><span class="psub">✎ = harness files rewritten by the meta-agent after this iteration</span></div><div class="pb">${chips}<div class="dim" style="margin-top:8px;font-size:12px">${changedIters.length} of ${allIters(setupId).length} iterations produced a harness change${changedIters.length ? " (diffs below)" : ""}.</div></div></div>
  ${sections}`;
}

/* ---------- view: interactions ---------- */
function vInteractions() {
  const s = S[setupId];
  const buckets = s.health;
  const calls = s.controller_calls;
  if (!buckets.length && !calls.length) return setupHeader(setupId) + `<div class="empty">no interaction data for this setup</div>`;
  const t0 = Math.min(...buckets.map((b) => b.t), ...calls.map((c) => c.t).filter(Boolean));
  const t1 = Math.max(...buckets.map((b) => b.t + 600), ...calls.map((c) => (c.t || 0) + (c.elapsed_s || 0)));
  const span = Math.max(1, t1 - t0);
  const X = (t) => 118 + ((t - t0) / span) * (W() - 126);
  const W = () => Math.max(600, (document.documentElement.clientWidth || 980) - 370);
  // iteration boundaries = controller call starts (the meta-agent phase ends each iteration)
  const itMarks = calls.filter((c) => c.t && c.iteration).map((c) => ({ t: c.t, n: c.iteration }));
  // track 1: agent exchanges per bucket
  const agentDots = buckets.map((b) => {
    const dom = Object.entries(b.models || {}).sort((a, bb) => bb[1] - a[1])[0];
    const col = b.n429 ? "#f87171" : (dom ? MODEL_COLOR[dom[0]] || "#22d3ee" : "#22d3ee");
    const r = Math.max(2.5, Math.min(9, Math.sqrt(b.exchanges) * 1.7));
    return { t: b.t, r, col, b };
  });
  const toolSummary = (b) => Object.entries(b.tools || {}).slice(0, 6).map(([t, c]) => `${t}×${c}`).join(", ");
  const dots = agentDots.map((d) => `<div class="tl-dot" data-act="popup:${d.t}" style="left:${X(d.t)}px;top:${20 - d.r / 2}px;width:${d.r * 2}px;height:${d.r * 2}px;background:${d.col};box-shadow:0 0 ${d.r}px ${d.col}55" title="${d.b.exchanges} exchanges @ ${d.b.ts}Z"></div>`).join("");
  const blocks = calls.map((c) => {
    const w = Math.max(8, ((c.elapsed_s || 300) / span) * (W() - 126));
    return `<div class="tl-block" data-act="popup:call-${c.id}" style="left:${X(c.t)}px;top:8px;width:${w}px;height:16px;background:#a78bfa;opacity:.85" title="call ${c.id} · iter ${c.iteration ?? "?"} · ${fmtDur(c.elapsed_s)}">${w > 46 ? "call-" + String(c.id).replace("call-", "") : ""}</div>`;
  }).join("");
  const marks = itMarks.map((m) => `<div class="tl-iter" style="left:${X(m.t)}px"><span class="lbl">it${m.n}</span></div>`).join("");
  const axisTicks = [];
  const step = 3600 * 2;
  for (let t = Math.ceil(t0 / step) * step; t < t1; t += step) axisTicks.push(t);
  const axis = axisTicks.map((t) => `<span style="left:${X(t)}px">${new Date(t * 1000).toISOString().slice(5, 16)}Z</span>`).join("");
  const popupData = {};
  agentDots.forEach((d) => popupData["popup:" + d.t] = { title: `agent exchanges @ ${d.b.ts}Z`, rows: [["exchanges", d.b.exchanges], ["429", d.b.n429], ["avg latency", d.b.latency_avg_ms !== null && d.b.latency_avg_ms !== undefined ? d.b.latency_avg_ms + " ms" : "—"], ["models", Object.entries(d.b.models || {}).map(([m, c]) => `${MODEL_SHORT[m] || m}×${c}`).join(" ") || "—"], ["top tools", toolSummary(d.b) || "—"]] });
  calls.forEach((c) => popupData["popup:call-" + c.id] = { title: `meta-agent call ${c.id} (iter ${c.iteration ?? "?"})`, rows: [["duration", fmtDur(c.elapsed_s)], ["started", fmtClock(c.t)], ["returncode", c.returncode ?? "—"], ["prompt", c.prompt_head.slice(0, 120) + "…"], ["decision", c.decision_tail.slice(-160)]] });
  window.__popupData = popupData;
  const healthBars = buckets.map((b) => ({ v: b.exchanges, label: b.ts, sub: b.n429 ? "429:" + b.n429 : "", bad: b.n429 > 0 }));
  return setupHeader(setupId) + `
  <div class="detail" style="margin-bottom:14px">
    <div class="panel"><div class="ph"><span class="pt">Agent exchanges over time</span><span class="psub">dot size = exchanges per 10-min bucket · red = 429s · hover for detail</span></div><div class="pb">${svgBars(healthBars, 520, 90)}</div></div>
    <div class="panel"><div class="ph"><span class="pt">Exchange ↔ meta-agent timeline</span><span class="psub">top track: agent · bottom: controller calls (purple)</span></div><div class="pb">
      <div class="timeline">
        <div class="tl-track"><span class="tllabel">AGENT</span><div class="tl-canvas">${marks}${dots}</div></div>
        <div class="tl-track" style="height:34px"><span class="tllabel">META</span><div class="tl-canvas">${blocks}</div></div>
        <div class="tl-axis">${axis}</div>
      </div>
    </div></div>
  </div>
  <div class="panel"><div class="ph"><span class="pt">Interaction ledger — every meta-agent call</span></div><div class="pb"><table class="tbl"><tr><th>call</th><th>iteration</th><th>start (UTC)</th><th>duration</th><th>rc</th><th>prompt → decision (excerpts)</th></tr>
    ${calls.map((c) => `<tr><td>${esc(c.id)}</td><td>${c.iteration ?? "—"}</td><td>${fmtClock(c.t)}</td><td>${fmtDur(c.elapsed_s)}</td><td>${c.returncode ?? "—"}</td><td style="max-width:520px;color:var(--dim)">${esc(c.prompt_head.slice(0, 90))}… <span class="faint">→</span> <span style="color:var(--txt)">${esc(c.decision_tail.slice(-140))}</span></td></tr>`).join("")}
  </table></div></div>`;
}

/* ---------- view: architecture ---------- */
function vArchitecture() {
  let totEx = 0, tot429 = 0;
  Object.values(S).forEach((s) => s.health.forEach((b) => { totEx += b.exchanges; tot429 += b.n429; }));
  const node = (n, d, c) => `<div class="fnode"><div class="fn">${n}</div><div class="fd">${d}</div>${c ? `<div class="fc">${c}</div>` : ""}</div>`;
  const arr = (l) => `<div class="farrow"><span>▶</span><span class="fl">${l}</span></div>`;
  return `
  <div class="panel"><div class="ph"><span class="pt">The memo-harness optimization loop</span><span class="psub">as executed in this experiment</span></div><div class="pb">
    <div class="flow">
      ${node("Harness bundle", "AGENTS.override.md · policy.json · memory.md · playbook.md", "evolves each iteration")}${arr("agent reads")}
      ${node("Agent", "Codex CLI · inner model", "super or ultra")}${arr("runs task → tool calls")}
      ${node("Verifier / Judge", "edgebench judge container", "score 0–100 → reward")}${arr("reward")}
      ${node("Experience bank", "trajectory · diagnosis · reward", `${Object.keys(S).length} setups · ${totEx} exchanges`) }${arr("evidence")}
      ${node("Meta-agent", "controller · outer model", "rewrites harness")}${arr("new harness →")}
      ${node("Distiller", "packs bundle → sandbox", "every 2 iters")}
    </div>
    <div class="dim" style="font-size:12.5px;margin-top:10px">10 iterations per setup. The <b style="color:var(--txt)">agent</b> solves the task inside a sandbox with a harness of policies and memory; the <b style="color:var(--txt)">judge</b> scores the result; the <b style="color:var(--txt)">bank</b> accumulates per-iteration experience; the <b style="color:var(--txt)">meta-agent</b> reads the bank and rewrites the harness to improve the next agent run — the "memo" the next agent inherits.</div>
  </div></div>
  <div class="archgrid">
    <div class="archcard"><h3><span class="ic">⚙</span>Harbor loop</h3><p>Drives iterations: launches the agent with the current harness, collects the reward, banks the trajectory, triggers the meta-agent, distills the harness into the sandbox image. Each setup runs its own loop on a dedicated port (8088–8091) with a 16 h budget.</p><span class="st">evidence → iterations view · sweep logs logs/sweep/setup-N.out</span></div>
    <div class="archcard"><h3><span class="ic">🤖</span>Agent (inner model)</h3><p>A Codex CLI session inside the sandbox that reads the harness (policy, memory, playbook) and solves the task. Its model is fixed per setup: super 120B or ultra 550B. Tools observed: exec_command, read, write, edit, web_search …</p><span class="st">evidence → iteration detail · tool chips · API logs logs/api/setup-N.jsonl</span></div>
    <div class="archcard"><h3><span class="ic">🧮</span>Judge / verifier</h3><p>Runs the agent's submitted artifact through the edgebench judge container and produces a 0–100 score (→ reward /100). The baseline "correct but uncalibrated" answer scores 7.012.</p><span class="st">evidence → diagnosis blocks in iteration detail</span></div>
    <div class="archcard"><h3><span class="ic">🗂</span>Experience bank</h3><p>One entry per iteration: reward, delta vs previous, trajectory (LLM calls, tools), verifier diagnosis, cost. The meta-agent's only input. <b style="color:var(--txt)">This is the memory of the system.</b></p><span class="st">evidence → artifacts/borden-setup-N/bank.json</span></div>
    <div class="archcard"><h3><span class="ic">🧠</span>Meta-agent (outer model)</h3><p>A second Codex CLI on the host that reads the bank and rewrites the harness bundle: tool policy, agent instructions, memory, playbook. It is the "controller" — the harness's only source of evolution. Model fixed per setup (super/ultra).</p><span class="st">evidence → interactions view · artifacts/…/controller/call-NNN.prompt.txt</span></div>
    <div class="archcard"><h3><span class="ic">📦</span>Distiller</h3><p>Packs the evolved harness into the sandbox image so the next agent iteration runs with the new policy. Runs every 2 iterations (distill_every). Was the source of two infrastructure stalls (DNS, rate limits).</p><span class="st">evidence → sweep logs · results/SUMMARY.md</span></div>
    <div class="archcard"><h3><span class="ic">🛰</span>API proxy & throttle</h3><p>All model traffic flows through a logging reverse proxy: full request/response bodies, model, latency, status. A token bucket (2/min agent, 1/min controller, burst 1) keeps traffic under the account's true ~6–8 RPM limit.</p><span class="st">evidence → 429 counts in overview · logs/api/*.jsonl</span></div>
    <div class="archcard"><h3><span class="ic">⚠</span>What went wrong (short version)</h3><p>The runbook assumed a 40 RPM API budget — the real limit is ~6–8 RPM, so super agents starved and banked zeros. Controllers intermittently used the wrong model (shared config, dead watcher). Two iterations were lost to a dual-loop launch error. Full forensic log: <b>results/SUMMARY.md</b>.</p><span class="st">429s logged: ${tot429} · clean re-run: setup-4 round 2</span></div>
  </div>`;
}

/* ---------- popup ---------- */
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-act]");
  if (!t) { $("#popup").style.display = "none"; return; }
  const [a, b] = t.dataset.act.split(":");
  if (a === "popup") {
    const d = (window.__popupData || {})["popup:" + b];
    if (d) {
      $("#popup").innerHTML = `<div style="font-weight:700;margin-bottom:6px;color:var(--cyan)">${esc(d.title)}</div>` + d.rows.map(([k, v]) => `<div class="prow"><span class="k">${esc(k)}</span><span style="text-align:right;max-width:230px">${esc(v)}</span></div>`).join("");
      const r = t.getBoundingClientRect();
      $("#popup").style.display = "block";
      $("#popup").style.left = Math.min(r.left, window.innerWidth - 360) + "px";
      $("#popup").style.top = (r.bottom + 8) + "px";
    }
  } else {
    $("#popup").style.display = "none";
  }
});

/* ---------- boot ---------- */
function applyHash() {
  const h = location.hash.replace("#nav-", "");
  if (h && ["overview", "setups", "evolution", "interactions", "architecture"].includes(h)) view = h;
}
applyHash();
document.querySelectorAll("#nav a").forEach((a) => a.addEventListener("click", () => { view = a.dataset.view; location.hash = "nav-" + view; render(); }));
window.addEventListener("hashchange", () => { applyHash(); renderAll(); });
function renderAll() {
  document.querySelectorAll("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.view === view));
  render();
}
renderAll();
