"""Interactive Context Engineering & Token Budget Studio (FastAPI on 127.0.0.1:8017)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

from src.budget import TokenBudget
from src.context_rot_demo import build_debugging_session
from src.strategies import run_all_strategies

app = FastAPI(title="Context Engineering & Token Budget Studio")


def compute_payload() -> dict:
    budget = TokenBudget(total_limit=4096)
    system_msg, tool_schemas, turns = build_debugging_session()
    results = run_all_strategies(budget, system_msg, tool_schemas, turns)
    return {
        "session_turns": len(turns),
        "budget_limit": budget.total_limit,
        "zone_limits": budget.zone_limits(),
        "strategies": {r.name: r.to_dict() for r in results},
        "order": [r.name for r in results],
    }


@app.get("/api/strategies")
def get_strategies() -> JSONResponse:
    return JSONResponse(compute_payload())


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Context Engineering &amp; Token Budget Studio — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #080E1C; --panel: #101A2F; --panel-2: #15223D; --border: #253659;
    --text: #E8F0FE; --muted: #93A8CE; --cyan: #38BDF8; --purple: #A78BFA;
    --amber: #FBBF24; --green: #34D399; --red: #F87171;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #12213F 0%, var(--bg) 55%);
    color: var(--text); font-family: "Inter", "Segoe UI", system-ui, sans-serif;
    padding: 28px 36px; min-height: 100vh;
  }
  header {
    display: flex; justify-content: space-between; align-items: center;
    margin-bottom: 22px; border-bottom: 1px solid var(--border); padding-bottom: 16px;
  }
  .brand h1 { font-size: 30px; font-weight: 800; letter-spacing: -0.02em; }
  .brand h1 span { color: var(--cyan); }
  .brand p { color: var(--muted); font-size: 16px; margin-top: 4px; }
  .budget-pill {
    background: rgba(56, 189, 248, 0.14); border: 1px solid rgba(56, 189, 248, 0.45);
    color: var(--cyan); padding: 10px 18px; border-radius: 999px;
    font-size: 16px; font-weight: 700; font-family: "Cascadia Code", monospace;
  }
  .switcher { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 22px; }
  .strat-btn {
    background: var(--panel); border: 2px solid var(--border); color: var(--text);
    border-radius: 14px; padding: 16px 18px; text-align: left; cursor: pointer; transition: all 0.18s ease;
  }
  .strat-btn:hover { border-color: var(--cyan); transform: translateY(-1px); }
  .strat-btn.active {
    background: linear-gradient(135deg, rgba(56,189,248,0.18), rgba(167,139,250,0.14));
    border-color: var(--cyan); box-shadow: 0 0 24px rgba(56,189,248,0.22);
  }
  .strat-btn .title { font-size: 18px; font-weight: 700; margin-bottom: 4px; }
  .strat-btn .sub { font-size: 14px; color: var(--muted); }
  .kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 22px; }
  .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 16px 20px; }
  .kpi .lbl { font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-bottom: 6px; }
  .kpi .val { font-size: 30px; font-weight: 800; font-family: "Cascadia Code", monospace; }
  .kpi .hint { font-size: 13px; color: var(--muted); margin-top: 4px; }
  .good { color: var(--green); } .bad { color: var(--red); } .warn { color: var(--amber); } .cyan { color: var(--cyan); }
  .bar-card { background: var(--panel); border: 1px solid var(--border); border-radius: 16px; padding: 20px 24px; margin-bottom: 22px; }
  .bar-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
  .bar-header h2 { font-size: 20px; font-weight: 700; }
  .bar-wrap { position: relative; height: 46px; background: #0B1324; border-radius: 10px; border: 1px solid var(--border); overflow: hidden; display: flex; }
  .seg { height: 100%; display: flex; align-items: center; justify-content: center; font-size: 13px; font-weight: 700; color: #06101F; white-space: nowrap; overflow: hidden; transition: width 0.35s ease; }
  .seg-sys { background: var(--cyan); } .seg-tools { background: var(--purple); } .seg-sum { background: var(--amber); }
  .seg-win { background: var(--green); } .seg-out { background: #64748B; color: #F8FAFC; }
  .seg-over { background: repeating-linear-gradient(45deg, #EF4444, #EF4444 10px, #B91C1C 10px, #B91C1C 20px); color: #FFF; }
  .legend { display: flex; flex-wrap: wrap; gap: 20px; margin-top: 14px; font-size: 14px; color: var(--muted); }
  .legend-item { display: flex; align-items: center; gap: 8px; font-family: "Cascadia Code", monospace; }
  .dot { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }
  .grid-2 { display: grid; grid-template-columns: 1.25fr 1fr; gap: 18px; }
  .panel { background: var(--panel); border: 1px solid var(--border); border-radius: 16px; padding: 18px 22px; }
  .panel h3 { font-size: 18px; font-weight: 700; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }
  .turn-list { max-height: 410px; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; padding-right: 6px; }
  .turn-row { display: grid; grid-template-columns: 62px 92px 80px 1fr 168px; align-items: center; gap: 10px; background: var(--panel-2); border: 1px solid #223354; border-radius: 10px; padding: 9px 12px; font-size: 14px; }
  .turn-num { font-family: "Cascadia Code", monospace; color: var(--cyan); font-weight: 700; }
  .turn-role { font-family: "Cascadia Code", monospace; font-weight: 700; color: var(--text); }
  .turn-tok { font-family: "Cascadia Code", monospace; color: var(--muted); text-align: right; }
  .turn-prev { color: #CBD5E1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pill { text-align: center; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 800; letter-spacing: 0.04em; text-transform: uppercase; }
  .st-active { background: rgba(52,211,153,0.16); color: var(--green); border: 1px solid rgba(52,211,153,0.45); }
  .st-pinned_in_checkpoint { background: rgba(56,189,248,0.18); color: var(--cyan); border: 1px solid rgba(56,189,248,0.5); }
  .st-compacted { background: rgba(251,191,36,0.16); color: var(--amber); border: 1px solid rgba(251,191,36,0.45); }
  .st-evicted { background: rgba(248,113,113,0.16); color: var(--red); border: 1px solid rgba(248,113,113,0.45); }
  pre.json-box { background: #070C18; border: 1px solid var(--border); border-radius: 12px; padding: 16px; font-family: "Cascadia Code", monospace; font-size: 13.5px; line-height: 1.5; color: #A5F3FC; max-height: 410px; overflow: auto; white-space: pre-wrap; }
  .diag-box { background: rgba(248,113,113,0.1); border: 1px solid rgba(248,113,113,0.45); border-radius: 12px; padding: 18px; color: #FECACA; font-size: 15px; line-height: 1.6; }
  .diag-box.warn-box { background: rgba(251,191,36,0.1); border-color: rgba(251,191,36,0.45); color: #FDE68A; }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>Context Engineering &amp; <span>Token Budget Studio</span></h1>
      <p>Emmanuel Corels Academy · 24-Turn Production Debugging Session · Real tiktoken (cl100k_base)</p>
    </div>
    <div class="budget-pill">HARD BUDGET: 4,096 TOKENS</div>
  </header>
  <section class="switcher" id="switcher">
    <button class="strat-btn" id="btn-unmanaged" onclick="selectStrategy('unmanaged')">
      <div class="title">1. Unmanaged Context</div><div class="sub">Raw 24 turns + verbose JSON tools</div>
    </button>
    <button class="strat-btn" id="btn-naive_truncation" onclick="selectStrategy('naive_truncation')">
      <div class="title">2. Naive Truncation</div><div class="sub">Drops oldest messages blindly</div>
    </button>
    <button class="strat-btn" id="btn-sliding_window" onclick="selectStrategy('sliding_window')">
      <div class="title">3. Sliding Window</div><div class="sub">Tool-pair-safe atomic blocks</div>
    </button>
    <button class="strat-btn" id="btn-structured_compaction" onclick="selectStrategy('structured_compaction')">
      <div class="title">4. Structured Compaction</div><div class="sub">5-zone budget + JSON checkpoint</div>
    </button>
  </section>
  <section class="kpis">
    <div class="kpi"><div class="lbl">Input Tokens</div><div class="val cyan" id="kpi-input">-</div><div class="hint" id="kpi-savings">vs. unmanaged baseline</div></div>
    <div class="kpi"><div class="lbl">Total Allocated</div><div class="val" id="kpi-total">-</div><div class="hint" id="kpi-status">Budget limit: 4,096 tok</div></div>
    <div class="kpi"><div class="lbl">Orphaned Tool Pairs</div><div class="val" id="kpi-orphans">-</div><div class="hint">tool_result without tool_call</div></div>
    <div class="kpi"><div class="lbl">Critical Facts Kept</div><div class="val" id="kpi-facts">-</div><div class="hint">Constraints, files, root cause</div></div>
    <div class="kpi"><div class="lbl">Est. Cost / 1k Calls</div><div class="val cyan" id="kpi-cost">-</div><div class="hint">@ $3.00 / 1M input tokens</div></div>
  </section>
  <section class="bar-card">
    <div class="bar-header"><h2 id="bar-title">5-Zone Token Budget Allocation</h2><span id="bar-badge" class="pill st-active">HEALTHY</span></div>
    <div class="bar-wrap" id="bar-wrap"></div>
    <div class="legend" id="bar-legend"></div>
  </section>
  <section class="grid-2">
    <div class="panel"><h3>Turn-by-Turn Context Inspector <span id="turn-summary" style="font-size:14px;color:var(--muted);"></span></h3><div class="turn-list" id="turn-list"></div></div>
    <div class="panel"><h3 id="right-title">Structured Compaction Checkpoint</h3><div id="right-content"></div></div>
  </section>
<script>
let DATA = null;
async function init() {
  const res = await fetch("/api/strategies");
  DATA = await res.json();
  selectStrategy("unmanaged");
}
function fmt(n) { return Number(n).toLocaleString("en-US"); }
function selectStrategy(key) {
  if (!DATA) return;
  document.querySelectorAll(".strat-btn").forEach(b => b.classList.remove("active"));
  const btn = document.getElementById("btn-" + key);
  if (btn) btn.classList.add("active");
  const s = DATA.strategies[key];
  const u = s.usage;
  const limit = s.budget_limit;
  document.getElementById("kpi-input").textContent = fmt(u.input_tokens);
  document.getElementById("kpi-savings").textContent = s.token_savings_pct > 0 ? ("-" + s.token_savings_pct.toFixed(1) + "% vs unmanaged") : "Baseline (0.0% saved)";
  const totalEl = document.getElementById("kpi-total");
  totalEl.textContent = fmt(u.total_allocated);
  totalEl.className = "val " + (s.over_budget ? "bad" : "good");
  document.getElementById("kpi-status").textContent = s.over_budget ? ("OVERFLOW by +" + fmt(u.total_allocated - limit) + " tok!") : (fmt(limit - u.total_allocated) + " tok spare capacity");
  const orphEl = document.getElementById("kpi-orphans");
  orphEl.textContent = String(s.orphaned_tool_results);
  orphEl.className = "val " + (s.orphaned_tool_results > 0 ? "bad" : "good");
  const factEl = document.getElementById("kpi-facts");
  factEl.textContent = s.facts_preserved + " / " + s.facts_total;
  factEl.className = "val " + (s.facts_preserved === s.facts_total ? "good" : (s.facts_preserved >= 2 ? "warn" : "bad"));
  document.getElementById("kpi-cost").textContent = "$" + u.cost_per_1k_calls_usd.toFixed(2);
  const denom = Math.max(limit, u.total_allocated);
  const segs = [
    { cls: "seg-sys", label: "System", tok: u.system, color: "#38BDF8", max: s.zone_limits.system },
    { cls: "seg-tools", label: "Tools", tok: u.tools, color: "#A78BFA", max: s.zone_limits.tools },
    { cls: "seg-sum", label: "Summary", tok: u.summary, color: "#FBBF24", max: s.zone_limits.summary },
    { cls: "seg-win", label: "Window", tok: u.window, color: "#34D399", max: s.zone_limits.window },
    { cls: "seg-out", label: "Output", tok: u.output_headroom, color: "#64748B", max: s.zone_limits.output_headroom },
  ];
  const barWrap = document.getElementById("bar-wrap");
  barWrap.innerHTML = "";
  for (const sg of segs) {
    if (sg.tok <= 0) continue;
    const pct = (sg.tok / denom) * 100;
    const div = document.createElement("div");
    div.className = "seg " + sg.cls;
    div.style.width = pct.toFixed(2) + "%";
    div.textContent = pct >= 8 ? (sg.label + " " + fmt(sg.tok)) : "";
    barWrap.appendChild(div);
  }
  if (s.over_budget) {
    const overTok = u.total_allocated - limit;
    const div = document.createElement("div");
    div.className = "seg seg-over";
    div.style.width = ((overTok / denom) * 100).toFixed(2) + "%";
    div.textContent = "+" + fmt(overTok) + " OVERFLOW";
    barWrap.appendChild(div);
  }
  const badge = document.getElementById("bar-badge");
  if (s.over_budget) { badge.className = "pill st-evicted"; badge.textContent = "CONTEXT ROT · OVERFLOW"; }
  else if (s.orphaned_tool_results > 0) { badge.className = "pill st-evicted"; badge.textContent = "BROKEN TOOL PAIRS"; }
  else if (s.facts_preserved < s.facts_total) { badge.className = "pill st-compacted"; badge.textContent = "UNDER BUDGET · EARLY FACTS LOST"; }
  else { badge.className = "pill st-active"; badge.textContent = "OPTIMAL · 100% FACTS INTACT"; }
  document.getElementById("bar-title").textContent = s.label + " — 5-Zone Token Allocation";
  document.getElementById("bar-legend").innerHTML = segs.map(sg =>
    "<div class='legend-item'><span class='dot' style='background:" + sg.color + "'></span>" + sg.label + ": <strong>" + fmt(sg.tok) + "</strong> / " + fmt(sg.max) + "</div>"
  ).join("");
  document.getElementById("turn-summary").textContent = s.kept_turn_count + " active / " + DATA.session_turns + " total turns";
  document.getElementById("turn-list").innerHTML = s.turn_statuses.map(t => {
    const lbl = t.status.replaceAll("_", " ");
    return "<div class='turn-row'><div class='turn-num'>T" + String(t.turn).padStart(2, "0") + "</div><div class='turn-role'>" + t.role + "</div><div class='turn-tok'>" + fmt(t.tokens) + " tok</div><div class='turn-prev'>" + t.preview.replace(/</g, "&lt;") + "</div><div class='pill st-" + t.status + "'>" + lbl + "</div></div>";
  }).join("");
  const rightTitle = document.getElementById("right-title");
  const rightContent = document.getElementById("right-content");
  if (s.compaction_checkpoint) {
    rightTitle.textContent = "Structured Compaction Checkpoint (Summary Zone)";
    rightContent.innerHTML = "<pre class='json-box'>" + JSON.stringify(s.compaction_checkpoint, null, 2) + "</pre>";
  } else if (key === "unmanaged") {
    rightTitle.textContent = "Diagnostic: Context Rot & Budget Overflow";
    rightContent.innerHTML = "<div class='diag-box'><strong>Why Unmanaged Context Fails in Production:</strong><br/><br/>• Raw JSON tool outputs flood the window.<br/>• Total allocated tokens (<strong>" + fmt(u.total_allocated) + "</strong>) burst past the <strong>4,096</strong> limit by <strong>+" + fmt(u.total_allocated - limit) + " tokens</strong>.<br/>• Critical Turn 1 constraints get buried and API input costs spike to <strong>$" + u.cost_per_1k_calls_usd.toFixed(2) + "</strong> per 1,000 calls.</div>";
  } else if (key === "naive_truncation") {
    rightTitle.textContent = "Diagnostic: Broken Tool Pairs & Evicted Safety Rules";
    rightContent.innerHTML = "<div class='diag-box'><strong>Why Naive Message Truncation Breaks Agents:</strong><br/><br/>• Dropping oldest messages one-by-one evicted Turn 1 safety constraints.<br/>• Only <strong>" + s.facts_preserved + " / " + s.facts_total + "</strong> critical facts survived.<br/>• Orphaned tool results: <strong>" + s.orphaned_tool_results + "</strong> (LLM APIs reject orphaned tool_result messages with HTTP 400!).</div>";
  } else {
    rightTitle.textContent = "Diagnostic: Tool-Pair-Safe Window (Missing Early Memory)";
    rightContent.innerHTML = "<div class='diag-box warn-box'><strong>Better, But Still Missing Early Constraints:</strong><br/><br/>• Grouping assistant tool_call + tool_result into indivisible atomic blocks guarantees <strong>0 orphaned pairs</strong>.<br/>• However, Turn 1 safety rules were still evicted — only <strong>" + s.facts_preserved + " / " + s.facts_total + "</strong> critical facts survived.<br/>• Switch to <strong>4. Structured Compaction</strong> to keep 100% of critical facts in a compact JSON checkpoint!</div>";
  }
}
init();
</script>
</body>
</html>"""
    return HTMLResponse(html)