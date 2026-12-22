#!/usr/bin/env python3
"""OnCallPilot — Live SRE Incident Command Center (FastAPI on port 8036)."""

from __future__ import annotations

import json
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from mcp_sre_server import (
    AUDIT_FILE,
    CATALOG_FILE,
    LOGS_DIR,
    METRICS_FILE,
    REPORTS_DIR,
    STATE_FILE,
    TRACE_FILE,
    _ensure_env,
    reset_incident_env,
)
from oncall_pilot_agent import run_oncall_pilot

app = FastAPI(title="OnCallPilot SRE Incident Command Center")


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@app.get("/api/state")
def get_state() -> dict:
    _ensure_env()
    metrics = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    catalog = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))["runbooks"]
    api_logs = _read_jsonl(LOGS_DIR / "checkout_api.jsonl")
    db_logs = _read_jsonl(LOGS_DIR / "db_pool.jsonl")
    audit = _read_jsonl(AUDIT_FILE)
    trace = _read_jsonl(TRACE_FILE)[-10:]
    tl_path = REPORTS_DIR / "incident_INC-9042_timeline.json"
    timeline = json.loads(tl_path.read_text(encoding="utf-8")) if tl_path.exists() else None
    return {
        "metrics": metrics,
        "state": state,
        "catalog": catalog,
        "api_logs": api_logs,
        "db_logs": db_logs,
        "audit": audit,
        "trace": trace,
        "timeline": timeline,
    }


@app.post("/api/reset")
def api_reset() -> dict:
    TRACE_FILE.write_text("", encoding="utf-8")
    reset_incident_env()
    return get_state()


@app.post("/api/triage")
async def api_triage() -> dict:
    report = await run_oncall_pilot(incident_id="INC-9042", reset=False)
    return {"report": report, "snapshot": get_state()}


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>OnCallPilot — SRE Incident Command Center</title>
<style>
  :root {
    --bg: #0b0716;
    --panel: #140e26;
    --panel-2: #1c1434;
    --border: #2f2254;
    --text: #f3f0ff;
    --muted: #a79bc8;
    --magenta: #f43f8e;
    --violet: #a855f7;
    --cyan: #22d3ee;
    --mint: #34d399;
    --amber: #fbbf24;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 12% 10%, #241142 0%, var(--bg) 55%);
    color: var(--text);
    font-family: "Inter", "DejaVu Sans", system-ui, sans-serif;
    padding: 28px 34px;
    min-height: 100vh;
  }
  .topbar {
    display: flex; justify-content: space-between; align-items: center;
    padding: 18px 24px; border-radius: 16px;
    background: linear-gradient(90deg, rgba(168,85,247,0.16), rgba(34,211,238,0.08));
    border: 1px solid var(--border);
    margin-bottom: 22px;
  }
  .brand h1 { font-size: 30px; font-weight: 800; letter-spacing: -0.02em; }
  .brand p { color: var(--muted); font-size: 16px; margin-top: 4px; }
  .actions { display: flex; gap: 14px; align-items: center; }
  .pill {
    padding: 10px 20px; border-radius: 999px; font-weight: 800; font-size: 17px;
    letter-spacing: 0.04em;
  }
  .pill.sev1 { background: rgba(244,63,142,0.22); color: #ff6aa8; border: 1.5px solid var(--magenta); }
  .pill.resolved { background: rgba(52,211,153,0.18); color: var(--mint); border: 1.5px solid var(--mint); }
  button {
    cursor: pointer; border: none; border-radius: 12px;
    padding: 13px 22px; font-size: 16px; font-weight: 700; transition: transform 0.12s ease;
  }
  button:hover { transform: translateY(-1px); }
  .btn-primary {
    background: linear-gradient(135deg, var(--violet), var(--cyan));
    color: #080414;
  }
  .btn-reset {
    background: var(--panel-2); color: var(--muted); border: 1px solid var(--border);
  }
  .kpi-grid {
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; margin-bottom: 22px;
  }
  .kpi {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 16px; padding: 20px 22px;
  }
  .kpi .label { color: var(--muted); font-size: 15px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; }
  .kpi .val { font-size: 40px; font-weight: 800; margin: 8px 0 6px; font-variant-numeric: tabular-nums; }
  .kpi .sub { font-size: 14px; color: var(--muted); }
  .bad { color: var(--magenta); }
  .good { color: var(--mint); }
  .accent { color: var(--cyan); }
  .main-grid {
    display: grid; grid-template-columns: 1.25fr 1fr; gap: 20px;
  }
  .card {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 16px; padding: 20px 22px;
  }
  .card h2 {
    font-size: 20px; font-weight: 700; margin-bottom: 14px;
    display: flex; justify-content: space-between; align-items: center;
  }
  .badge {
    font-size: 13px; padding: 4px 10px; border-radius: 8px; font-weight: 700;
  }
  .b-red { background: rgba(244,63,142,0.2); color: #ff7ab6; border: 1px solid rgba(244,63,142,0.5); }
  .b-green { background: rgba(52,211,153,0.18); color: var(--mint); border: 1px solid rgba(52,211,153,0.45); }
  .b-cyan { background: rgba(34,211,238,0.16); color: var(--cyan); border: 1px solid rgba(34,211,238,0.45); }
  .b-amber { background: rgba(251,191,36,0.16); color: var(--amber); border: 1px solid rgba(251,191,36,0.45); }
  .log-box {
    font-family: "Cascadia Code", "DejaVu Sans Mono", monospace;
    font-size: 14px; line-height: 1.55;
    background: #0a0614; border: 1px solid #261b47; border-radius: 12px;
    padding: 14px; max-height: 255px; overflow-y: auto;
  }
  .log-line { margin-bottom: 6px; color: #d8d2f0; }
  .log-err { color: #ff7ab6; }
  .log-warn { color: var(--amber); }
  .rb-row {
    display: flex; justify-content: space-between; align-items: center;
    padding: 13px 15px; border-radius: 12px; background: var(--panel-2);
    border: 1px solid var(--border); margin-bottom: 10px;
  }
  .rb-title { font-size: 15px; font-weight: 700; }
  .rb-sub { font-size: 13px; color: var(--muted); margin-top: 3px; }
  .trace-row {
    display: flex; justify-content: space-between; gap: 12px;
    padding: 9px 12px; border-radius: 10px; background: #0d081c;
    border-left: 3px solid var(--cyan); margin-bottom: 8px;
    font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; font-size: 13.5px;
  }
  .trace-row.blocked { border-left-color: var(--magenta); }
  .trace-row.resolved { border-left-color: var(--mint); }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>OnCallPilot · SRE Incident Command Center</h1>
      <p>Emmanuel Corels Academy · MCP Telemetry Correlation &amp; Policy-Gated Runbook Execution</p>
    </div>
    <div class="actions">
      <div id="status-pill" class="pill sev1">INC-9042 · SEV-1 ACTIVE</div>
      <button id="triage-btn" class="btn-primary" onclick="runTriage()">Autonomous Triage &amp; Remediate</button>
      <button id="reset-btn" class="btn-reset" onclick="resetEnv()">Reset SEV-1</button>
    </div>
  </div>

  <div class="kpi-grid">
    <div class="kpi">
      <div class="label">checkout-api p99 Latency</div>
      <div id="kpi-p99" class="val bad">4820 ms</div>
      <div class="sub">SLO Target: &lt; 250 ms</div>
    </div>
    <div class="kpi">
      <div class="label">HTTP 503 Error Rate</div>
      <div id="kpi-503" class="val bad">34.8%</div>
      <div class="sub">SLO Target: &lt; 0.5%</div>
    </div>
    <div class="kpi">
      <div class="label">DB Pool Saturation</div>
      <div id="kpi-pool" class="val bad">20 / 20</div>
      <div id="kpi-idle" class="sub">16 leaked idle transactions</div>
    </div>
    <div class="kpi">
      <div class="label">Active Deploy / MTTR</div>
      <div id="kpi-deploy" class="val accent">v2.14.3</div>
      <div id="kpi-mttr" class="sub">MTTD: 12s · MTTR: Pending</div>
    </div>
  </div>

  <div class="main-grid">
    <div style="display:flex; flex-direction:column; gap:18px;">
      <div class="card">
        <h2>Correlated Telemetry &amp; Root-Cause Logs <span id="rc-badge" class="badge b-red">PG_POOL_EXHAUSTED · 0.97</span></h2>
        <div id="log-box" class="log-box"></div>
      </div>
      <div class="card">
        <h2>Live MCP Tool Audit Trail <span id="audit-badge" class="badge b-cyan">stdio · 4 tools</span></h2>
        <div id="trace-box"></div>
      </div>
    </div>

    <div style="display:flex; flex-direction:column; gap:18px;">
      <div class="card">
        <h2>Runbook Policy Guardrail Matrix <span class="badge b-amber">RB-99 Blocked</span></h2>
        <div id="rb-box"></div>
      </div>
      <div class="card">
        <h2>Executive Incident Timeline <span id="tl-badge" class="badge b-cyan">INC-9042</span></h2>
        <div id="tl-box" style="font-size:15px; line-height:1.65; color:var(--muted);">
          Awaiting autonomous MCP triage and remediation...
        </div>
      </div>
    </div>
  </div>

<script>
async function refresh() {
  const res = await fetch('/api/state');
  render(await res.json());
}

function render(data) {
  const m = data.metrics;
  const s = data.state;
  const resolved = m.status === 'RESOLVED';

  const pill = document.getElementById('status-pill');
  pill.className = 'pill ' + (resolved ? 'resolved' : 'sev1');
  pill.textContent = resolved ? (m.incident_id + ' · RESOLVED · SLO RESTORED') : (m.incident_id + ' · ' + m.severity + ' ACTIVE');

  const p99 = document.getElementById('kpi-p99');
  p99.textContent = m.p99_latency_ms + ' ms';
  p99.className = 'val ' + (resolved ? 'good' : 'bad');

  const e503 = document.getElementById('kpi-503');
  e503.textContent = m.error_503_rate_pct + '%';
  e503.className = 'val ' + (resolved ? 'good' : 'bad');

  const pool = document.getElementById('kpi-pool');
  pool.textContent = m.db_pool_used + ' / ' + m.db_pool_max;
  pool.className = 'val ' + (resolved ? 'good' : 'bad');
  document.getElementById('kpi-idle').textContent = m.idle_tx_leaked + ' leaked idle transactions';

  document.getElementById('kpi-deploy').textContent = s.deploy_version;
  document.getElementById('kpi-mttr').textContent = 'MTTD: ' + m.mttd_seconds + 's · MTTR: ' + (m.mttr_seconds ? m.mttr_seconds + 's' : 'Pending');

  const rcBadge = document.getElementById('rc-badge');
  rcBadge.className = 'badge ' + (resolved ? 'b-green' : 'b-red');
  rcBadge.textContent = resolved ? 'REMEDIATED · PG_POOL_EXHAUSTED' : 'PG_POOL_EXHAUSTED · conf 0.97';

  const logs = [].concat(data.api_logs, data.db_logs);
  document.getElementById('log-box').innerHTML = logs.map(function(l) {
    const cls = l.level === 'ERROR' ? 'log-err' : (l.level === 'WARN' ? 'log-warn' : '');
    return '<div class="log-line ' + cls + '">[' + l.ts.slice(11,19) + '] <b>' + l.service + '</b> ' + l.level + ': ' + l.msg + '</div>';
  }).join('');

  document.getElementById('rb-box').innerHTML = data.catalog.map(function(rb) {
    const isBlocked = rb.tier !== 'AUTO_APPROVED';
    const isApplied = (s.applied_runbooks || []).indexOf(rb.id) !== -1;
    const badge = isBlocked
      ? '<span class="badge b-red">HUMAN_APPROVAL_REQUIRED · BLOCKED</span>'
      : (isApplied ? '<span class="badge b-green">AUTO_APPROVED · EXECUTED</span>' : '<span class="badge b-cyan">AUTO_APPROVED</span>');
    return '<div class="rb-row"><div><div class="rb-title">' + rb.id + ' · ' + rb.title + '</div><div class="rb-sub">Steps: ' + rb.steps.join(' -> ') + '</div></div>' + badge + '</div>';
  }).join('');

  const traceBox = document.getElementById('trace-box');
  if (!data.trace.length) {
    traceBox.innerHTML = '<div style="color:var(--muted); font-size:15px;">Ready — click Autonomous Triage &amp; Remediate to invoke MCP tools.</div>';
  } else {
    traceBox.innerHTML = data.trace.map(function(t) {
      const cls = (t.status === 'BLOCKED' || t.status === 'DENIED') ? 'blocked' : (t.status === 'RESOLVED' ? 'resolved' : '');
      return '<div class="trace-row ' + cls + '"><span><b>' + t.tool + '</b> · ' + t.summary + '</span><span>' + t.status + '</span></div>';
    }).join('');
  }

  const tlBox = document.getElementById('tl-box');
  if (data.timeline) {
    const tl = data.timeline;
    tlBox.innerHTML =
      '<div style="color:var(--mint); font-weight:700; margin-bottom:6px;">Postmortem Published · ' + tl.incident_id + ' (' + tl.final_status + ')</div>' +
      '<div><b>Root Cause:</b> ' + tl.root_cause + '</div>' +
      '<div><b>SLO Proof:</b> p99 4820ms &rarr; <span style="color:var(--mint);font-weight:700">' + tl.after_metrics.p99_latency_ms + 'ms</span> · 503 34.8% &rarr; <span style="color:var(--mint);font-weight:700">' + tl.after_metrics.error_503_rate_pct + '%</span></div>' +
      '<div><b>Deploy &amp; Pool:</b> ' + tl.after_metrics.deploy + ' · db_pool_max=' + tl.after_metrics.db_pool_max + ' · Audit entries=' + tl.audit_event_count + '</div>';
  } else {
    tlBox.innerHTML = 'Awaiting autonomous MCP triage and remediation...';
  }
}

async function runTriage() {
  const btn = document.getElementById('triage-btn');
  btn.textContent = 'Running MCP Triage...';
  btn.disabled = true;
  try {
    const res = await fetch('/api/triage', { method: 'POST' });
    const data = await res.json();
    render(data.snapshot);
  } finally {
    btn.textContent = 'Autonomous Triage & Remediate';
    btn.disabled = false;
  }
}

async function resetEnv() {
  const res = await fetch('/api/reset', { method: 'POST' });
  render(await res.json());
}

refresh();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML_PAGE
