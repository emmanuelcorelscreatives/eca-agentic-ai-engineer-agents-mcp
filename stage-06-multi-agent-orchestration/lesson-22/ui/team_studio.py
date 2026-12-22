"""Interactive Multi-Agent Team Mission Control Web UI (FastAPI on 127.0.0.1:8022)."""

from __future__ import annotations

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from src.team_orchestrator import TeamOrchestrator

app = FastAPI(title="Multi-Agent Team Mission Control")


@app.get("/api/run")
def run_team_mission(
    scenario: str = Query("pg_failover", pattern="^(pg_failover|payments_rate_limit)$"),
    max_revisions: int = Query(3, ge=1, le=5),
):
    orch = TeamOrchestrator(max_revisions=max_revisions, max_total_steps=12)
    report = orch.run_mission(scenario_id=scenario)
    return report.model_dump()


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Multi-Agent Team Mission Control - Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #070d1a; --panel: #0f172a; --card: #131f38; --border: #1e3256;
    --text: #e2e8f0; --muted: #94a3b8; --cyan: #38bdf8;
    --emerald: #34d399; --amber: #fbbf24; --rose: #fb7185; --indigo: #818cf8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
    background: radial-gradient(circle at top right, #0e2240 0%, var(--bg) 55%);
    color: var(--text); padding: 24px 30px; min-height: 100vh;
  }
  .topbar {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 1px solid var(--border); padding-bottom: 14px; margin-bottom: 18px;
  }
  .brand h1 { font-size: 30px; font-weight: 800; letter-spacing: -0.5px; color: #f8fafc; }
  .brand p { font-size: 16px; color: var(--cyan); margin-top: 3px; font-weight: 600; }
  .controls { display: flex; gap: 12px; align-items: center; }
  select, button {
    font-size: 16px; font-weight: 600; padding: 10px 16px; border-radius: 10px;
    border: 1px solid var(--border); background: var(--card); color: var(--text); cursor: pointer;
  }
  button.primary {
    background: linear-gradient(135deg, #0284c7, #2563eb); border-color: #38bdf8;
    color: #fff; padding: 10px 22px; box-shadow: 0 0 20px rgba(56, 189, 248, 0.25);
  }
  .kpi-bar { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 18px; }
  .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 12px 16px; }
  .kpi .label { font-size: 12px; text-transform: uppercase; letter-spacing: 0.8px; color: var(--muted); }
  .kpi .val { font-size: 24px; font-weight: 800; margin-top: 4px; }
  .status-APPROVED { color: var(--emerald); }
  .status-BUDGET_EXCEEDED { color: var(--rose); }
  .swimlanes { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }
  .lane { background: var(--panel); border: 1px solid var(--border); border-top: 4px solid var(--cyan); border-radius: 12px; padding: 14px 16px; }
  .lane.researcher { border-top-color: var(--indigo); }
  .lane.executor { border-top-color: var(--amber); }
  .lane.reviewer { border-top-color: var(--emerald); }
  .lane-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
  .lane-title { font-size: 19px; font-weight: 800; }
  .pill { font-size: 12px; font-weight: 700; padding: 4px 10px; border-radius: 999px; background: rgba(56,189,248,0.15); color: var(--cyan); }
  .pill.green { background: rgba(52,211,153,0.18); color: var(--emerald); }
  .pill.red { background: rgba(251,113,133,0.18); color: var(--rose); }
  .pill.amber { background: rgba(251,191,36,0.18); color: var(--amber); }
  .lane-meta { font-size: 14px; color: var(--muted); line-height: 1.45; }
  .main-grid { display: grid; grid-template-columns: 1.05fr 1.15fr; gap: 18px; }
  .panel { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 18px; }
  .panel h2 { font-size: 19px; font-weight: 800; margin-bottom: 12px; color: #f8fafc; }
  .msg-row {
    display: grid; grid-template-columns: 76px 195px 1fr 78px; gap: 10px; align-items: center;
    padding: 10px 12px; border-radius: 10px; background: var(--card);
    border: 1px solid rgba(255,255,255,0.05); margin-bottom: 8px; font-size: 14px;
  }
  .msg-id { font-family: monospace; color: var(--cyan); font-weight: 700; }
  .msg-route { font-weight: 700; color: #f1f5f9; }
  .msg-tok { text-align: right; font-family: monospace; color: var(--muted); }
  .diff-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }
  .rev-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; }
  .rev-card.rejected { border-color: rgba(251,113,133,0.6); }
  .rev-card.approved { border-color: rgba(52,211,153,0.6); }
  .rev-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .rev-head h3 { font-size: 17px; font-weight: 800; }
  .kv { font-family: monospace; font-size: 13px; line-height: 1.6; color: #cbd5e1; }
  .bad { color: var(--rose); font-weight: 700; }
  .good { color: var(--emerald); font-weight: 700; }
  .rubric { list-style: none; display: grid; gap: 6px; font-size: 14px; }
  .rubric li { padding: 7px 11px; border-radius: 8px; background: rgba(52,211,153,0.09); border-left: 4px solid var(--emerald); }
  .rubric li.fail { background: rgba(251,113,133,0.1); border-left-color: var(--rose); }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>Multi-Agent Team Mission Control</h1>
      <p>Emmanuel Corels Academy &middot; Shared Typed Blackboard &amp; Quality Gate</p>
    </div>
    <div class="controls">
      <select id="scenario-select">
        <option value="pg_failover">PostgreSQL Read-Replica Failover</option>
        <option value="payments_rate_limit">Payments v3 Rate-Limit Rollout</option>
      </select>
      <select id="cap-select">
        <option value="3">Max Revisions: 3 (Self-Repair)</option>
        <option value="1">Max Revisions: 1 (Strict Cap)</option>
      </select>
      <button id="btn-run" class="primary" onclick="runMission()">Run Team Mission</button>
    </div>
  </div>
  <div class="kpi-bar">
    <div class="kpi"><div class="label">Mission Status</div><div id="kpi-status" class="val">-</div></div>
    <div class="kpi"><div class="label">Revisions Run</div><div id="kpi-revs" class="val">-</div></div>
    <div class="kpi"><div class="label">Bus Messages</div><div id="kpi-msgs" class="val">-</div></div>
    <div class="kpi"><div class="label">Token Budget</div><div id="kpi-tokens" class="val">-</div></div>
    <div class="kpi"><div class="label">Final Score</div><div id="kpi-score" class="val">-</div></div>
  </div>
  <div class="swimlanes" id="swimlanes"></div>
  <div class="main-grid">
    <div class="panel">
      <h2>Shared Blackboard &amp; Message Bus Timeline</h2>
      <div id="bus-timeline"></div>
    </div>
    <div class="panel">
      <h2>Revision Diff &amp; Reviewer SLA Rubric</h2>
      <div class="diff-grid" id="diff-grid"></div>
      <ul class="rubric" id="rubric-list"></ul>
    </div>
  </div>
<script>
async function runMission() {
  var scenario = document.getElementById('scenario-select').value;
  var maxRevs = document.getElementById('cap-select').value;
  var res = await fetch('/api/run?scenario=' + scenario + '&max_revisions=' + maxRevs);
  var data = await res.json();
  render(data);
}
function render(data) {
  var b = data.blackboard;
  var st = document.getElementById('kpi-status');
  st.textContent = data.final_status;
  st.className = 'val status-' + data.final_status;
  document.getElementById('kpi-revs').textContent = data.revisions_run + ' / ' + b.max_revisions;
  document.getElementById('kpi-msgs').textContent = data.total_messages;
  document.getElementById('kpi-tokens').textContent = data.total_tokens.toLocaleString() + ' tok';
  document.getElementById('kpi-score').textContent = Math.round(data.final_score * 100) + '% (' + data.final_score.toFixed(2) + ')';

  var roles = [
    { key: 'planner', title: '1. Planner', desc: 'Decomposes goal into T1 -> T2 -> T3 with 5 SLA criteria' },
    { key: 'researcher', title: '2. Researcher', desc: 'Queries local KB -> ' + b.evidence_cards.length + ' cited EvidenceCards' },
    { key: 'executor', title: '3. Executor', desc: 'Builds runbook drafts (' + b.drafts.length + ' revision' + (b.drafts.length > 1 ? 's' : '') + ')' },
    { key: 'reviewer', title: '4. Reviewer', desc: 'Audits every criterion & emits structured fixes' }
  ];
  document.getElementById('swimlanes').innerHTML = roles.map(function(r) {
    var steps = b.agent_steps[r.key] || 0;
    var tok = b.agent_tokens[r.key] || 0;
    var badgeCls = r.key === 'reviewer' ? (data.final_status === 'APPROVED' ? 'green' : 'red') : '';
    var badgeText = r.key === 'reviewer' ? data.final_status : (steps + ' step' + (steps !== 1 ? 's' : ''));
    return '<div class="lane ' + r.key + '">' +
      '<div class="lane-head"><div class="lane-title">' + r.title + '</div><span class="pill ' + badgeCls + '">' + badgeText + '</span></div>' +
      '<div class="lane-meta">' + r.desc + '<br/><strong>' + tok + ' tokens</strong> logged on Blackboard</div></div>';
  }).join('');

  document.getElementById('bus-timeline').innerHTML = b.messages.map(function(m) {
    return '<div class="msg-row">' +
      '<div class="msg-id">' + m.message_id + '</div>' +
      '<div class="msg-route">' + m.sender + ' &rarr; ' + m.recipient + '</div>' +
      '<div>' + m.payload_summary + '</div>' +
      '<div class="msg-tok">' + m.token_estimate + ' tok</div></div>';
  }).join('');

  var d1 = b.drafts[0], v1 = b.verdicts[0], d2 = b.drafts[1], v2 = b.verdicts[1];
  var diffHtml = '';
  if (d1 && v1) {
    diffHtml += '<div class="rev-card rejected">' +
      '<div class="rev-head"><h3>Revision 1</h3><span class="pill red">' + v1.decision + ' &middot; ' + v1.score.toFixed(2) + '</span></div>' +
      '<div class="kv">rto_seconds: <span class="good">' + d1.rto_seconds + 's</span><br/>' +
      'health_check_timeout_ms: <span class="bad">' + d1.health_check_timeout_ms + ' ms (STALE)</span><br/>' +
      'rollback_trigger: <span class="bad">MISSING</span><br/>' +
      'cited_cards: ' + d1.cited_cards.join(', ') + '</div></div>';
  }
  if (d2 && v2) {
    diffHtml += '<div class="rev-card approved">' +
      '<div class="rev-head"><h3>Revision 2</h3><span class="pill green">' + v2.decision + ' &middot; ' + v2.score.toFixed(2) + '</span></div>' +
      '<div class="kv">rto_seconds: <span class="good">' + d2.rto_seconds + 's</span><br/>' +
      'health_check_timeout_ms: <span class="good">' + d2.health_check_timeout_ms + ' ms (VERIFIED)</span><br/>' +
      'rollback_trigger: <span class="good">ARMED [EV-04]</span><br/>' +
      'cited_cards: ' + d2.cited_cards.join(', ') + '</div></div>';
  } else {
    diffHtml += '<div class="rev-card rejected">' +
      '<div class="rev-head"><h3>Revision 2</h3><span class="pill amber">HALTED BY CAP</span></div>' +
      '<div class="kv">max_revisions = ' + b.max_revisions + '<br/>' +
      'Guardrail prevented extra retries.<br/>Status: <span class="bad">BUDGET_EXCEEDED</span></div></div>';
  }
  document.getElementById('diff-grid').innerHTML = diffHtml;

  var latestV = v2 || v1;
  var items = latestV.passed_criteria.map(function(c) { return '<li>&#10003; ' + c + '</li>'; })
    .concat(latestV.failed_criteria.map(function(c) { return '<li class="fail">&#10007; ' + c + '</li>'; }));
  document.getElementById('rubric-list').innerHTML = items.join('');
}
window.addEventListener('DOMContentLoaded', runMission);
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE
