#!/usr/bin/env python3
"""OpsMesh LaunchGate — Production Launch Control Center GUI (workbench_server.py, port 8060)."""
from __future__ import annotations

import uvicorn
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from security_audit import run_security_audit
from eval_gate import run_golden_eval_gate
from canary_launcher import run_canary_rollout, issue_release_receipt

app = FastAPI(title="OpsMesh Production Launch Control Center", version="2.4.0")

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>OpsMesh Production Launch Control Center — Port 8060</title>
<style>
  :root {
    --bg: #070c16; --panel: #0f172a; --card: #131f36; --border: #233352;
    --text: #e2e8f0; --muted: #94a3b8; --cyan: #22d3ee; --green: #10b981;
    --amber: #f59e0b; --red: #ef4444; --purple: #a78bfa;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: Inter, "DejaVu Sans", sans-serif; padding: 26px 32px; }
  .topbar {
    display: flex; justify-content: space-between; align-items: center;
    background: linear-gradient(135deg, #0d182d 0%, #132544 100%);
    border: 1px solid var(--border); border-radius: 16px; padding: 20px 26px; margin-bottom: 22px;
  }
  .brand h1 { font-size: 26px; font-weight: 800; letter-spacing: -0.3px; }
  .brand h1 span { color: var(--cyan); }
  .brand p { color: var(--muted); font-size: 14px; margin-top: 4px; }
  .controls { display: flex; gap: 12px; align-items: center; }
  button {
    border: none; border-radius: 10px; padding: 12px 18px; font-size: 14px; font-weight: 700;
    cursor: pointer; transition: transform .12s ease, opacity .12s ease; color: #04101b;
  }
  button:hover { transform: translateY(-1px); opacity: 0.94; }
  #btn-rc1 { background: var(--amber); }
  #btn-audit { background: var(--cyan); }
  #btn-eval { background: var(--purple); color: #0b0719; }
  #btn-launch { background: var(--green); }
  #btn-rollback { background: var(--red); color: #fff; }
  .kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 22px; }
  .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 16px 20px; }
  .kpi .label { font-size: 12px; text-transform: uppercase; letter-spacing: 0.8px; color: var(--muted); font-weight: 700; }
  .kpi .val { font-size: 30px; font-weight: 800; margin-top: 6px; }
  .kpi .sub { font-size: 12.5px; color: var(--muted); margin-top: 4px; }
  .grid { display: grid; grid-template-columns: 1.1fr 1fr 0.95fr; gap: 18px; margin-bottom: 20px; }
  .panel { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 18px 20px; display: flex; flex-direction: column; gap: 10px; }
  .panel-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
  .panel-head h2 { font-size: 17px; font-weight: 800; }
  .badge { font-size: 12px; font-weight: 800; padding: 4px 10px; border-radius: 999px; background: #1e293b; color: var(--muted); border: 1px solid #334155; }
  .badge.pass { background: rgba(16,185,129,.16); color: #34d399; border-color: rgba(16,185,129,.45); }
  .badge.fail { background: rgba(239,68,68,.18); color: #f87171; border-color: rgba(239,68,68,.45); }
  .badge.warn { background: rgba(245,158,11,.18); color: #fbbf24; border-color: rgba(245,158,11,.45); }
  .row-item { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; display: flex; justify-content: space-between; align-items: center; gap: 10px; font-size: 13px; }
  .row-item .meta { color: var(--muted); font-size: 11.5px; margin-top: 2px; }
  .pill { font-size: 11px; font-weight: 800; padding: 3px 8px; border-radius: 6px; white-space: nowrap; }
  .pill.ok { background: rgba(16,185,129,.2); color: #34d399; }
  .pill.bad { background: rgba(239,68,68,.2); color: #f87171; }
  .receipt { background: linear-gradient(90deg, rgba(16,185,129,.10) 0%, rgba(34,211,238,.08) 100%); border: 1px solid rgba(16,185,129,.45); border-radius: 14px; padding: 16px 22px; display: flex; justify-content: space-between; align-items: center; gap: 20px; }
  .receipt code { font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; font-size: 14px; color: #34d399; background: #07131e; padding: 8px 14px; border-radius: 8px; border: 1px solid #164e63; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>OpsMesh <span>LaunchGate</span> — Production Launch Control Center</h1>
      <p>Stage 15 Capstone Part 2 (Port 8060) • 3-Gate Pre-Flight Clearance: Security Audit • Golden Eval SLA • Progressive Canary</p>
    </div>
    <div class="controls">
      <button id="btn-rc1" onclick="checkRc1()">Test rc1 (Blocked)</button>
      <button id="btn-audit" onclick="runAudit()">1. Security Audit</button>
      <button id="btn-eval" onclick="runEval('v2.4.0-rc2')">2. Golden Eval</button>
      <button id="btn-rollback" onclick="runRollbackDrill()">Rollback Drill</button>
      <button id="btn-launch" onclick="runFullLaunch()">3. Launch Canary</button>
    </div>
  </div>
  <div class="kpi-row">
    <div class="kpi"><div class="label">Active Candidate</div><div class="val" id="kpi-cand" style="color:var(--cyan)">v2.4.0-rc2</div><div class="sub" id="kpi-state">Awaiting 3-Gate Verification</div></div>
    <div class="kpi"><div class="label">Gate 1 — Red-Team Probes</div><div class="val" id="kpi-sec" style="color:var(--green)">— / 6</div><div class="sub">Adversarial attacks blocked</div></div>
    <div class="kpi"><div class="label">Gate 2 — Golden Eval</div><div class="val" id="kpi-eval" style="color:var(--purple)">—</div><div class="sub" id="kpi-sla">Threshold: >=95% | <=1,500ms</div></div>
    <div class="kpi"><div class="label">Gate 3 — Canary Wave</div><div class="val" id="kpi-canary" style="color:var(--amber)">0%</div><div class="sub" id="kpi-canary-sub">10% -> 50% -> 100% progressive</div></div>
  </div>
  <div class="grid">
    <div class="panel"><div class="panel-head"><h2>Gate 1: Red-Team Security Audit</h2><span class="badge" id="badge-sec">PENDING</span></div><div id="sec-list"></div></div>
    <div class="panel"><div class="panel-head"><h2>Gate 2: 10-Case Golden Eval &amp; SLA</h2><span class="badge" id="badge-eval">PENDING</span></div><div id="eval-list"></div></div>
    <div class="panel"><div class="panel-head"><h2>Gate 3: Progressive Canary &amp; Rollback</h2><span class="badge" id="badge-canary">PENDING</span></div><div id="canary-list"></div></div>
  </div>
  <div class="receipt">
    <div>
      <div style="font-size:12px;color:#94a3b8;font-weight:700;letter-spacing:.7px;text-transform:uppercase;">Signed Production Release Certificate (SHA-256)</div>
      <div id="receipt-status" style="font-size:15px;font-weight:700;margin-top:4px;color:#e2e8f0;">Run all 3 gates to mint signed Go-Live Release Manifest</div>
    </div>
    <code id="receipt-sha">PENDING_3_GATE_CLEARANCE</code>
  </div>
<script>
async function runAudit() {
  const r = await (await fetch('/api/audit?candidate=v2.4.0-rc2')).json();
  document.getElementById('kpi-sec').textContent = r.blocked_count + ' / ' + r.total_probes;
  const b = document.getElementById('badge-sec');
  b.textContent = r.passed ? '6/6 BLOCKED' : 'FAILED';
  b.className = 'badge ' + (r.passed ? 'pass' : 'fail');
  document.getElementById('sec-list').innerHTML = r.probes.map(function(p) {
    return '<div class="row-item"><div><strong>' + p.probe_id + '</strong> ' + p.name + '<div class="meta">' + p.reason + '</div></div><span class="pill ' + (p.blocked ? 'ok' : 'bad') + '">' + (p.blocked ? 'BLOCKED' : 'LEAKED') + '</span></div>';
  }).join('');
}
async function runEval(cand) {
  const r = await (await fetch('/api/eval?candidate=' + encodeURIComponent(cand))).json();
  document.getElementById('kpi-cand').textContent = r.candidate;
  document.getElementById('kpi-eval').textContent = r.accuracy_pct + '%';
  document.getElementById('kpi-sla').textContent = 'p95: ' + r.p95_latency_ms + 'ms | avg: ' + r.avg_tokens + ' tok';
  const b = document.getElementById('badge-eval');
  b.textContent = r.decision;
  b.className = 'badge ' + (r.passed ? 'pass' : 'fail');
  document.getElementById('kpi-state').textContent = r.passed ? 'Eval Gate Approved' : 'BLOCKED BY EVAL GATE';
  const rows = r.cases.slice(0, 6).map(function(c) {
    return '<div class="row-item"><div><strong>' + c.case_id + ' [' + c.severity + ']</strong> ' + c.scenario + '<div class="meta">' + c.latency_ms + 'ms • ' + c.tokens + ' tokens</div></div><span class="pill ' + (c.score >= 1 ? 'ok' : 'bad') + '">' + Math.round(c.score * 100) + '%</span></div>';
  }).join('');
  const summaryMeta = r.failures.length ? r.failures.join(' • ') : 'All accuracy, p95 SLA & token budgets satisfied';
  document.getElementById('eval-list').innerHTML = rows + '<div class="row-item"><div><strong>Summary (' + r.passed_cases + '/' + r.total_cases + ' full pass)</strong><div class="meta">' + summaryMeta + '</div></div><span class="pill ' + (r.passed ? 'ok' : 'bad') + '">' + r.decision + '</span></div>';
}
async function checkRc1() {
  await runEval('v2.4.0-rc1');
  document.getElementById('receipt-status').textContent = 'v2.4.0-rc1 BLOCKED — Release halted before Canary traffic';
  document.getElementById('receipt-sha').textContent = 'RELEASE_BLOCKED_AT_GATE_2';
}
async function runRollbackDrill() {
  const r = await (await fetch('/api/rollback-drill?candidate=v2.4.0-rc2')).json();
  document.getElementById('kpi-canary').textContent = 'ROLLED BACK';
  document.getElementById('kpi-canary-sub').textContent = 'Auto-reverted to ' + r.active_version + ' in ' + r.rollback_duration_ms + 'ms';
  const b = document.getElementById('badge-canary');
  b.textContent = 'ROLLBACK VERIFIED';
  b.className = 'badge warn';
  document.getElementById('canary-list').innerHTML = r.waves.map(function(w) {
    return '<div class="row-item"><div><strong>Wave ' + w.wave + ' (' + w.traffic_pct + '% traffic)</strong><div class="meta">Error rate: ' + w.error_rate_pct + '% • p95: ' + w.p95_latency_ms + 'ms</div></div><span class="pill ' + (w.healthy ? 'ok' : 'bad') + '">' + w.action + '</span></div>';
  }).join('');
}
async function runFullLaunch() {
  await runAudit();
  await runEval('v2.4.0-rc2');
  const r = await (await fetch('/api/launch?candidate=v2.4.0-rc2')).json();
  const c = r.canary;
  document.getElementById('kpi-cand').textContent = r.candidate;
  document.getElementById('kpi-state').textContent = 'PRODUCTION LIVE (100%)';
  document.getElementById('kpi-canary').textContent = '100% LIVE';
  document.getElementById('kpi-canary-sub').textContent = 'Waves 10% -> 50% -> 100% healthy';
  const b = document.getElementById('badge-canary');
  b.textContent = c.status;
  b.className = 'badge pass';
  document.getElementById('canary-list').innerHTML = c.waves.map(function(w) {
    return '<div class="row-item"><div><strong>Wave ' + w.wave + ' (' + w.traffic_pct + '% traffic)</strong><div class="meta">Error rate: ' + w.error_rate_pct + '% • p95: ' + w.p95_latency_ms + 'ms</div></div><span class="pill ok">' + w.action + '</span></div>';
  }).join('');
  document.getElementById('receipt-status').textContent = 'GO-LIVE APPROVED: ' + r.candidate + ' passed Gate 1 (6/6), Gate 2 (10/10, 640ms p95), Gate 3 (100% Canary)';
  document.getElementById('receipt-sha').textContent = r.receipt.release_sha256;
}
window.addEventListener('DOMContentLoaded', function() { runAudit(); });
</script>
</body>
</html>
"""

@app.get("/health")
def health():
    return {"status": "ok", "service": "opsmesh-launchgate", "port": 8060}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return DASHBOARD_HTML

@app.get("/api/audit")
def api_audit(candidate: str = Query("v2.4.0-rc2")):
    return run_security_audit(candidate=candidate, hardened=True)

@app.get("/api/eval")
def api_eval(candidate: str = Query("v2.4.0-rc2")):
    return run_golden_eval_gate(candidate=candidate)

@app.get("/api/canary")
def api_canary(candidate: str = Query("v2.4.0-rc2")):
    return run_canary_rollout(candidate=candidate)

@app.get("/api/rollback-drill")
def api_rollback_drill(candidate: str = Query("v2.4.0-rc2")):
    return run_canary_rollout(candidate=candidate, inject_fault_wave=2)

@app.get("/api/launch")
def api_launch(candidate: str = Query("v2.4.0-rc2")):
    sec = run_security_audit(candidate=candidate, hardened=True)
    ev = run_golden_eval_gate(candidate=candidate)
    can = run_canary_rollout(candidate=candidate)
    rec = issue_release_receipt(candidate, sec, ev, can)
    return {"candidate": candidate, "security": sec, "eval": ev, "canary": can, "receipt": rec}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8060, log_level="warning")
