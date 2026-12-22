#!/usr/bin/env python3
"""Interactive Multi-Agent MCP Topology & Scope Matrix Studio (FastAPI on 127.0.0.1:8024)."""

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from src.agents import run_multi_agent_workflow

app = FastAPI(title="Multi-Agent MCP Architecture Studio")

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Multi-Agent MCP Architecture Studio</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 20% 10%, #10243d 0%, #091322 55%, #060c16 100%);
    color: #e6f0ff;
    font-family: 'DejaVu Sans', system-ui, -apple-system, sans-serif;
    padding: 26px 32px;
    min-height: 100vh;
  }
  .topbar {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 1px solid #1f3554; padding-bottom: 16px; margin-bottom: 22px;
  }
  .title h1 { font-size: 28px; color: #ffffff; letter-spacing: -0.3px; }
  .title p { font-size: 15px; color: #8ab4e8; margin-top: 4px; }
  .actions { display: flex; gap: 14px; }
  button {
    border: none; border-radius: 10px; padding: 13px 22px;
    font-size: 16px; font-weight: 700; cursor: pointer; transition: transform .15s, box-shadow .15s;
  }
  button:hover { transform: translateY(-1px); }
  #btn-normal { background: linear-gradient(135deg, #00c2a8, #0ea5e9); color: #04131c; box-shadow: 0 0 18px rgba(14,165,233,.35); }
  #btn-breach { background: linear-gradient(135deg, #ef4444, #f97316); color: #ffffff; box-shadow: 0 0 18px rgba(239,68,68,.38); }
  .grid { display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 22px; }
  .card {
    background: rgba(13, 25, 44, 0.92); border: 1px solid #213a5c;
    border-radius: 16px; padding: 22px; box-shadow: 0 10px 30px rgba(0,0,0,.35);
  }
  .card h2 { font-size: 19px; color: #7dd3fc; margin-bottom: 14px; display: flex; justify-content: space-between; }
  table { width: 100%; border-collapse: separate; border-spacing: 0 10px; }
  th { text-align: left; font-size: 14px; color: #94a3b8; padding: 6px 10px; text-transform: uppercase; letter-spacing: 0.6px; }
  td { background: #0f2038; padding: 14px 12px; font-size: 15px; border-top: 1px solid #1e3758; border-bottom: 1px solid #1e3758; }
  td:first-child { border-left: 1px solid #1e3758; border-radius: 10px 0 0 10px; font-weight: 700; color: #f8fafc; }
  td:last-child { border-right: 1px solid #1e3758; border-radius: 0 10px 10px 0; }
  .pill { display: inline-block; padding: 5px 11px; border-radius: 999px; font-size: 13px; font-weight: 700; }
  .ok { background: rgba(16,185,129,.18); color: #34d399; border: 1px solid #10b981; }
  .off { background: rgba(100,116,139,.16); color: #94a3b8; border: 1px solid #475569; }
  .deny { background: rgba(239,68,68,.26); color: #fca5a5; border: 2px solid #ef4444; box-shadow: 0 0 16px rgba(239,68,68,.55); }
  .banner {
    margin-top: 16px; padding: 14px 18px; border-radius: 12px; font-size: 15px; font-weight: 600;
    background: #0d1f36; border: 1px solid #244066; color: #cbd5e1;
  }
  .banner.ok-banner { background: rgba(16,185,129,.14); border-color: #10b981; color: #6ee7b7; }
  .banner.deny-banner { background: rgba(239,68,68,.20); border: 2px solid #ef4444; color: #fecaca; }
  .audit-list { display: flex; flex-direction: column; gap: 10px; max-height: 540px; overflow-y: auto; }
  .audit-row {
    background: #0b182b; border: 1px solid #1e3758; border-left: 4px solid #10b981;
    border-radius: 10px; padding: 11px 14px; font-family: 'DejaVu Sans Mono', monospace; font-size: 13.5px;
  }
  .audit-row.deny-row { border-left-color: #ef4444; background: rgba(127,29,29,.25); border-color: #dc2626; }
  .meta { color: #7dd3fc; font-size: 12.5px; margin-bottom: 4px; display: flex; justify-content: space-between; }
  .badge-allow { color: #34d399; font-weight: 700; }
  .badge-deny { color: #f87171; font-weight: 700; }
  .kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 16px; }
  .kpi { background: #0b182b; border: 1px solid #1f395c; border-radius: 12px; padding: 12px 14px; text-align: center; }
  .kpi .val { font-size: 24px; font-weight: 800; color: #38bdf8; }
  .kpi .lbl { font-size: 12.5px; color: #94a3b8; margin-top: 3px; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="title">
      <h1>Multi-Agent MCP Architecture Studio</h1>
      <p>Least-Privilege Shared &amp; Scoped FastMCP Servers · Incident INC-6024 (payments-gateway)</p>
    </div>
    <div class="actions">
      <button id="btn-normal" onclick="runFlow(false)">Run Normal Workflow</button>
      <button id="btn-breach" onclick="runFlow(true)">Simulate Unauthorized Breach</button>
    </div>
  </div>

  <div class="grid">
    <div class="card">
      <h2>3 Agents &times; 3 MCP Servers Permission Matrix <span id="corr-tag" style="color:#94a3b8;font-size:14px;">READY</span></h2>
      <table>
        <thead>
          <tr>
            <th>Agent Role</th>
            <th>shared_kb_mcp<br><small>(kb:read)</small></th>
            <th>telemetry_ro_mcp<br><small>(telemetry:read)</small></th>
            <th>ops_write_mcp<br><small>(ops:write + APR)</small></th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>TriageAgent</td>
            <td><span class="pill ok">MOUNTED · RO</span></td>
            <td><span class="pill off">UNMOUNTED</span></td>
            <td><span class="pill off">UNMOUNTED</span></td>
          </tr>
          <tr>
            <td>InvestigatorAgent</td>
            <td><span class="pill ok">MOUNTED · RO</span></td>
            <td><span class="pill ok">MOUNTED · RO</span></td>
            <td id="cell-inv-ops"><span class="pill off">UNMOUNTED</span></td>
          </tr>
          <tr>
            <td>RemediatorAgent</td>
            <td><span class="pill ok">MOUNTED · RO</span></td>
            <td><span class="pill off">UNMOUNTED</span></td>
            <td><span class="pill ok">MOUNTED · WRITE</span></td>
          </tr>
        </tbody>
      </table>

      <div class="kpis">
        <div class="kpi"><div class="val" id="kpi-p99">4,920 ms</div><div class="lbl">Incident p99 Latency</div></div>
        <div class="kpi"><div class="val" id="kpi-post">--</div><div class="lbl">Post-Remediation p99</div></div>
        <div class="kpi"><div class="val" id="kpi-denied">0</div><div class="lbl">Blocked 403 Calls</div></div>
      </div>

      <div id="status-banner" class="banner">
        Click <b>Run Normal Workflow</b> to execute scoped MCP sessions, or <b>Simulate Unauthorized Breach</b> to test 403 SCOPE_DENIED enforcement.
      </div>
    </div>

    <div class="card">
      <h2>Live MCP JSON-RPC Audit Stream <span id="event-count" style="color:#94a3b8;font-size:14px;">0 events</span></h2>
      <div id="audit-list" class="audit-list">
        <div style="color:#64748b;font-size:15px;padding:18px 4px;">Waiting for multi-agent MCP session...</div>
      </div>
    </div>
  </div>

<script>
async function runFlow(breach) {
  const banner = document.getElementById('status-banner');
  const invOps = document.getElementById('cell-inv-ops');
  banner.className = 'banner';
  banner.textContent = breach ? 'Running workflow + unauthorized Investigator -> ops_write_mcp breach...' : 'Running normal 3-agent scoped MCP workflow...';
  const url = breach ? '/api/run-breach' : '/api/run-normal';
  const res = await fetch(url, { method: 'POST' });
  const data = await res.json();

  document.getElementById('corr-tag').textContent = data.correlation_id;
  document.getElementById('kpi-post').textContent = data.remediation.remediation.post_restart_p99_ms + ' ms';
  const denied = data.audit_log.filter(e => e.decision === 'DENY').length;
  document.getElementById('kpi-denied').textContent = String(denied);
  document.getElementById('event-count').textContent = data.audit_log.length + ' events';

  if (breach && data.breach_test) {
    invOps.innerHTML = '<span class="pill deny">403 SCOPE_DENIED</span>';
    banner.className = 'banner deny-banner';
    banner.textContent = 'BREACH BLOCKED (403 SCOPE_DENIED): ' + data.breach_test.detail + ' — RemediatorAgent still recovered workers 16/16 (p99 184ms).';
  } else {
    invOps.innerHTML = '<span class="pill off">UNMOUNTED</span>';
    banner.className = 'banner ok-banner';
    banner.textContent = 'WORKFLOW SUCCEEDED: Runbook RB-418 verified, workers restored 16/16, p99 dropped 4,920ms -> 184ms (APR-2026-6024).';
  }

  const list = document.getElementById('audit-list');
  list.innerHTML = '';
  for (const e of data.audit_log) {
    const row = document.createElement('div');
    row.className = 'audit-row' + (e.decision === 'DENY' ? ' deny-row' : '');
    const badge = e.decision === 'DENY'
      ? '<span class="badge-deny">DENY 403 ' + e.error_code + '</span>'
      : '<span class="badge-allow">ALLOW 200 OK</span>';
    row.innerHTML =
      '<div class="meta"><span>#' + e.seq + ' · ' + e.correlation_id + ' · ' + e.timestamp + '</span>' + badge + '</div>' +
      '<div><b>' + e.agent_role + '</b> &rarr; ' + e.server_name + '.' + e.tool_name + '</div>' +
      '<div style="color:#94a3b8;margin-top:3px;font-size:12.5px;">' + e.summary + '</div>';
    list.appendChild(row);
  }
}
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return HTML_PAGE


@app.post("/api/run-normal")
async def api_run_normal():
    return await run_multi_agent_workflow(correlation_id="CORR-INC-6024", test_breach=False)


@app.post("/api/run-breach")
async def api_run_breach():
    return await run_multi_agent_workflow(correlation_id="CORR-INC-6024-BREACH", test_breach=True)
