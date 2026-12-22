"""Interactive LangGraph State & Checkpoint Studio (FastAPI on 127.0.0.1:8023)."""

from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

from src.graph import (
    approve_and_resume,
    build_incident_graph,
    fork_from_checkpoint,
    list_checkpoints,
)
from src.state import make_initial_state

app = FastAPI(title="LangGraph State & Checkpoint Studio")
DB_PATH = Path("data/studio_checkpoints.db")
THREAD_ID = "inc-4023-studio"

def _snapshot_payload() -> dict:
    if not DB_PATH.exists():
        return {
            "thread_id": THREAD_ID,
            "initialized": False,
            "status": "IDLE",
            "next": [],
            "values": {},
            "checkpoints": [],
            "pre_exec_checkpoint_id": None,
        }
    graph, conn = build_incident_graph(db_path=DB_PATH, interrupt_for_approval=True)
    try:
        cfg = {"configurable": {"thread_id": THREAD_ID}}
        snap = graph.get_state(cfg)
        history = list_checkpoints(graph, THREAD_ID)
        pre_exec = next(
            (r["checkpoint_id"] for r in history if r["next"] == ["execute_remediation"] and not r["human_approved"]),
            None,
        )
        vals = snap.values or {}
        return {
            "thread_id": THREAD_ID,
            "initialized": bool(vals),
            "status": vals.get("status", "IDLE"),
            "next": list(snap.next) if snap else [],
            "values": vals,
            "checkpoints": history,
            "pre_exec_checkpoint_id": pre_exec,
        }
    finally:
        conn.close()

@app.get("/api/state")
def api_state():
    return JSONResponse(_snapshot_payload())

@app.post("/api/run")
def api_run():
    if DB_PATH.exists():
        DB_PATH.unlink()
    graph, conn = build_incident_graph(db_path=DB_PATH, interrupt_for_approval=True)
    try:
        cfg = {"configurable": {"thread_id": THREAD_ID}}
        graph.invoke(make_initial_state(), cfg)
    finally:
        conn.close()
    return JSONResponse(_snapshot_payload())

@app.post("/api/approve")
def api_approve():
    graph, conn = build_incident_graph(db_path=DB_PATH, interrupt_for_approval=True)
    try:
        approve_and_resume(graph, thread_id=THREAD_ID)
    finally:
        conn.close()
    return JSONResponse(_snapshot_payload())

@app.post("/api/fork")
def api_fork():
    graph, conn = build_incident_graph(db_path=DB_PATH, interrupt_for_approval=True)
    try:
        history = list_checkpoints(graph, THREAD_ID)
        pre_exec = next(
            r["checkpoint_id"]
            for r in history
            if r["next"] == ["execute_remediation"] and not r["human_approved"]
        )
        fork_from_checkpoint(
            graph,
            thread_id=THREAD_ID,
            checkpoint_id=pre_exec,
            new_strategy="canary_patch",
        )
    finally:
        conn.close()
    return JSONResponse(_snapshot_payload())

@app.post("/api/reset")
def api_reset():
    if DB_PATH.exists():
        DB_PATH.unlink()
    return JSONResponse(_snapshot_payload())

HTML_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8" />
<title>LangGraph State &amp; Checkpoint Studio — Emmanuel Corels Academy</title>
<style>
  :root { --bg:#070D19; --panel:#0F172A; --panel2:#111C33; --border:#1E293B; --cyan:#38BDF8; --violet:#A78BFA; --green:#22C55E; --amber:#F59E0B; --text:#F8FAFC; --muted:#94A3B8; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { background:var(--bg); color:var(--text); font-family:DejaVu Sans,system-ui,sans-serif; padding:26px 32px; font-size:18px; }
  .topbar { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border); padding-bottom:16px; margin-bottom:20px; }
  .brand h1 { font-size:30px; font-weight:800; } .brand h1 span { color:var(--cyan); }
  .brand p { color:var(--muted); font-size:16px; margin-top:4px; }
  .controls { display:flex; gap:12px; flex-wrap:wrap; }
  button { border:none; border-radius:10px; padding:12px 18px; font-size:16px; font-weight:700; cursor:pointer; }
  button:disabled { opacity:0.4; cursor:not-allowed; }
  .btn-run { background:linear-gradient(135deg,#0284C7,#38BDF8); color:#04131E; }
  .btn-approve { background:linear-gradient(135deg,#16A34A,#22C55E); color:#03190B; }
  .btn-fork { background:linear-gradient(135deg,#7C3AED,#A78BFA); color:#FFFFFF; }
  .btn-reset { background:#1E293B; color:#CBD5E1; border:1px solid #334155; }
  .metrics { display:grid; grid-template-columns:repeat(5,1fr); gap:14px; margin-bottom:20px; }
  .metric { background:var(--panel); border:1px solid var(--border); border-radius:14px; padding:14px 18px; }
  .metric .k { font-size:13px; text-transform:uppercase; letter-spacing:0.08em; color:var(--muted); }
  .metric .v { font-size:23px; font-weight:800; margin-top:6px; font-family:Cascadia Code,monospace; }
  .v.cyan{color:var(--cyan)} .v.amber{color:var(--amber)} .v.green{color:var(--green)} .v.violet{color:var(--violet)}
  .grid { display:grid; grid-template-columns:1.25fr 1fr; gap:18px; }
  .card { background:var(--panel); border:1px solid var(--border); border-radius:16px; padding:18px 20px; }
  .card h2 { font-size:20px; font-weight:700; margin-bottom:12px; display:flex; justify-content:space-between; align-items:center; }
  .pill { font-size:13px; padding:5px 12px; border-radius:999px; font-weight:700; font-family:Cascadia Code,monospace; }
  .pill-idle { background:#1E293B; color:#94A3B8; }
  .pill-paused { background:rgba(245,158,11,0.2); color:#FBBF24; border:1px solid #F59E0B; }
  .pill-resolved { background:rgba(34,197,94,0.2); color:#4ADE80; border:1px solid #22C55E; }
  svg { width:100%; height:330px; background:#091122; border-radius:12px; border:1px solid #1E293B; }
  .node-rect { rx:14; ry:14; stroke-width:2.5; }
  .node-idle { fill:#111C33; stroke:#334155; } .node-done { fill:#0D2A1F; stroke:#22C55E; } .node-paused { fill:#2B1F0A; stroke:#F59E0B; }
  .node-title { fill:#F8FAFC; font-size:15px; font-weight:700; font-family:Cascadia Code,monospace; }
  .node-sub { fill:#94A3B8; font-size:12px; }
  .edge { stroke:#38BDF8; stroke-width:2.8; fill:none; }
  .edge-loop { stroke:#A78BFA; stroke-width:2.5; stroke-dasharray:8 6; fill:none; }
  .timeline { max-height:330px; overflow-y:auto; display:flex; flex-direction:column; gap:8px; }
  .ckpt-row { background:var(--panel2); border:1px solid #1E293B; border-radius:10px; padding:10px 14px; display:flex; justify-content:space-between; font-family:Cascadia Code,monospace; font-size:14px; }
  .ckpt-row.paused { border-color:var(--amber); background:rgba(245,158,11,0.1); }
  .ckpt-row.fork { border-color:var(--violet); background:rgba(167,139,250,0.12); }
  .bottom-grid { display:grid; grid-template-columns:1fr 1fr; gap:18px; margin-top:18px; }
  .list-box { display:flex; flex-direction:column; gap:8px; max-height:240px; overflow-y:auto; }
  .item { background:#0B1324; border-left:4px solid var(--cyan); padding:9px 14px; border-radius:8px; font-family:Cascadia Code,monospace; font-size:14px; color:#E2E8F0; }
  .item.audit { border-left-color:var(--violet); }
</style></head><body>
  <div class="topbar"><div class="brand"><h1><span>LangGraph</span> State &amp; Checkpoint Studio</h1><p>Emmanuel Corels Academy · SQLite Checkpointer · Thread: <strong style="color:#38BDF8">inc-4023-studio</strong></p></div>
  <div class="controls">
    <button id="btn-run" class="btn-run" onclick="runAction('/api/run')">1. Run INC-4023 (Pause at Gate)</button>
    <button id="btn-approve" class="btn-approve" onclick="runAction('/api/approve')" disabled>2. Approve &amp; Resume</button>
    <button id="btn-fork" class="btn-fork" onclick="runAction('/api/fork')" disabled>3. Time-Travel Fork (Canary)</button>
    <button id="btn-reset" class="btn-reset" onclick="runAction('/api/reset')">Reset DB</button>
  </div></div>
  <div class="metrics">
    <div class="metric"><div class="k">Graph Status</div><div id="m-status" class="v cyan">IDLE</div></div>
    <div class="metric"><div class="k">Confidence / Attempts</div><div id="m-conf" class="v amber">0.00 (0/3)</div></div>
    <div class="metric"><div class="k">Active Strategy</div><div id="m-strat" class="v violet">-</div></div>
    <div class="metric"><div class="k">Evidence Reducer</div><div id="m-ev" class="v green">0 items</div></div>
    <div class="metric"><div class="k">SQLite Checkpoints</div><div id="m-ckpts" class="v cyan">0 saved</div></div>
  </div>
  <div class="grid"><div class="card"><h2>Live StateGraph Topology <span id="next-pill" class="pill pill-idle">next: START</span></h2>
  <svg viewBox="0 0 920 330"><defs>
    <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#38BDF8" /></marker>
    <marker id="arr-p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#A78BFA" /></marker></defs>
    <line x1="170" y1="80" x2="225" y2="80" class="edge" marker-end="url(#arr)" />
    <line x1="405" y1="80" x2="460" y2="80" class="edge" marker-end="url(#arr)" />
    <line x1="640" y1="80" x2="695" y2="80" class="edge" marker-end="url(#arr)" />
    <line x1="797" y1="125" x2="797" y2="200" class="edge" marker-end="url(#arr)" />
    <path d="M 520 125 C 520 185, 390 185, 390 205" class="edge-loop" marker-end="url(#arr-p)" />
    <path d="M 455 205 C 455 165, 575 165, 575 125" class="edge-loop" marker-end="url(#arr-p)" />
    <text x="300" y="176" fill="#A78BFA" font-size="13" font-family="Cascadia Code">conf &lt; 0.85 (cycle)</text>
    <text x="646" y="66" fill="#22C55E" font-size="12" font-family="Cascadia Code">&gt;= 0.85</text>
    <g id="n-intake"><rect x="20" y="35" width="150" height="90" class="node-rect node-idle" /><text x="95" y="73" text-anchor="middle" class="node-title">intake</text><text x="95" y="98" text-anchor="middle" class="node-sub">Validate Alert</text></g>
    <g id="n-enrich"><rect x="225" y="35" width="180" height="90" class="node-rect node-idle" /><text x="315" y="73" text-anchor="middle" class="node-title">enrich_telemetry</text><text x="315" y="98" text-anchor="middle" class="node-sub">+2 Surface Metrics</text></g>
    <g id="n-diagnose"><rect x="460" y="35" width="180" height="90" class="node-rect node-idle" /><text x="550" y="73" text-anchor="middle" class="node-title">diagnose</text><text x="550" y="98" text-anchor="middle" class="node-sub">Score Confidence</text></g>
    <g id="n-probe"><rect x="310" y="205" width="210" height="90" class="node-rect node-idle" /><text x="415" y="243" text-anchor="middle" class="node-title">deep_probe</text><text x="415" y="268" text-anchor="middle" class="node-sub">Trace Lock Wait</text></g>
    <g id="n-exec"><rect x="695" y="35" width="205" height="90" class="node-rect node-idle" /><text x="797" y="70" text-anchor="middle" class="node-title">execute_remediation</text><text x="797" y="96" text-anchor="middle" class="node-sub">interrupt_before Gate</text></g>
    <g id="n-verify"><rect x="695" y="200" width="205" height="90" class="node-rect node-idle" /><text x="797" y="238" text-anchor="middle" class="node-title">verify</text><text x="797" y="263" text-anchor="middle" class="node-sub">Post-Fix SLO Check</text></g>
  </svg></div>
  <div class="card"><h2>SQLite Checkpoint Timeline <span class="pill pill-idle">get_state_history()</span></h2>
  <div id="timeline" class="timeline"><div class="ckpt-row">Click 1. Run INC-4023 to start and save checkpoints.</div></div></div></div>
  <div class="bottom-grid">
    <div class="card"><h2>Evidence Reducer <span class="pill pill-idle">operator.add</span></h2><div id="evidence-list" class="list-box"></div></div>
    <div class="card"><h2>Audit Log Reducer <span class="pill pill-idle">Append-Only History</span></h2><div id="audit-list" class="list-box"></div></div>
  </div>
<script>
function setNode(id, cls) { var r = document.querySelector('#' + id + ' rect'); if (r) r.setAttribute('class', 'node-rect ' + cls); }
function render(data) {
  var v = data.values || {}; var next = data.next || []; var st = data.status || 'IDLE';
  document.getElementById('m-status').textContent = st;
  document.getElementById('m-conf').textContent = (v.confidence || 0).toFixed(2) + ' (' + (v.attempts || 0) + '/' + (v.max_attempts || 3) + ')';
  document.getElementById('m-strat').textContent = v.strategy || '-';
  document.getElementById('m-ev').textContent = (v.evidence || []).length + ' items';
  document.getElementById('m-ckpts').textContent = (data.checkpoints || []).length + ' saved';
  var pill = document.getElementById('next-pill');
  if (next.indexOf('execute_remediation') >= 0) { pill.textContent = 'PAUSED before execute_remediation'; pill.className = 'pill pill-paused'; }
  else if (st === 'RESOLVED') { pill.textContent = 'COMPLETED -> END'; pill.className = 'pill pill-resolved'; }
  else { pill.textContent = 'next: START'; pill.className = 'pill pill-idle'; }
  document.getElementById('btn-approve').disabled = next.indexOf('execute_remediation') < 0;
  document.getElementById('btn-fork').disabled = !data.pre_exec_checkpoint_id || st !== 'RESOLVED';
  var d = data.initialized;
  setNode('n-intake', d ? 'node-done' : 'node-idle');
  setNode('n-enrich', d ? 'node-done' : 'node-idle');
  setNode('n-diagnose', d ? 'node-done' : 'node-idle');
  setNode('n-probe', (v.attempts || 0) >= 2 ? 'node-done' : 'node-idle');
  if (next.indexOf('execute_remediation') >= 0) { setNode('n-exec', 'node-paused'); setNode('n-verify', 'node-idle'); }
  else if (st === 'RESOLVED') { setNode('n-exec', 'node-done'); setNode('n-verify', 'node-done'); }
  else { setNode('n-exec', 'node-idle'); setNode('n-verify', 'node-idle'); }
  var tl = document.getElementById('timeline');
  if (!data.checkpoints || !data.checkpoints.length) { tl.innerHTML = '<div class="ckpt-row">No checkpoints yet.</div>'; }
  else { tl.innerHTML = data.checkpoints.map(function(c) {
    var isP = c.next.indexOf('execute_remediation') >= 0 && !c.human_approved;
    var isF = c.strategy === 'canary_patch';
    var cls = isF ? 'ckpt-row fork' : (isP ? 'ckpt-row paused' : 'ckpt-row');
    return '<div class="' + cls + '"><span>step=' + c.step + ' · ' + c.checkpoint_id.slice(-8) + '</span><span>' + c.status + ' (' + c.confidence.toFixed(2) + ')</span><span>next=' + (c.next.length ? c.next[0] : 'END') + '</span></div>';
  }).join(''); }
  document.getElementById('evidence-list').innerHTML = (v.evidence || []).map(function(e, i) { return '<div class="item">#' + (i+1) + ' ' + e + '</div>'; }).join('') || '<div class="item">Waiting for telemetry...</div>';
  document.getElementById('audit-list').innerHTML = (v.audit_log || []).map(function(a, i) { return '<div class="item audit">#' + (i+1) + ' ' + a + '</div>'; }).join('') || '<div class="item audit">Waiting for execution...</div>';
}
function runAction(url) { fetch(url, { method: 'POST' }).then(function(r){ return r.json(); }).then(render); }
fetch('/api/state').then(function(r){ return r.json(); }).then(render);
</script></body></html>
"""

@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE
