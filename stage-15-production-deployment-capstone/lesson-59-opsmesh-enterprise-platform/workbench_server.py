#!/usr/bin/env python3
"""OpsMesh Enterprise Operations Command Center (Port 8059)."""
from __future__ import annotations

from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from opsmesh_core import OpsMeshPlatform

app = FastAPI(title="OpsMesh Enterprise Operations Command Center", version="1.0.0")
PLATFORM = OpsMeshPlatform()


class DecisionRequest(BaseModel):
    decision: str = "APPROVE"
    approver: str = "sre-oncall-lead"


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "opsmesh-command-center",
        "port": 8059,
        "mcp_servers": ["mcp-telemetry", "mcp-runbooks", "mcp-remediation"],
        "agents": ["TriageAgent", "DiagnosticsAgent", "RunbookAgent", "SupervisorGate"],
    }


@app.get("/api/state")
def get_state() -> dict[str, Any]:
    run = PLATFORM.last_run
    return {
        "privilege_matrix": PLATFORM.get_privilege_matrix(),
        "has_run": run is not None,
        "triage": run.triage.model_dump() if run else None,
        "diagnostics": run.diagnostics.model_dump() if run else None,
        "runbook": run.runbook.model_dump() if run else None,
        "diff_preview": run.diff_preview if run else None,
        "outcome": run.outcome.model_dump() if (run and run.outcome) else None,
        "prompt_tokens": run.prompt_tokens if run else 0,
        "estimated_cost_usd": run.estimated_cost_usd if run else 0.0,
        "router_log": run.router_log if run else [],
    }


@app.post("/api/run-incident")
def run_incident() -> dict[str, Any]:
    PLATFORM.run_until_approval_gate()
    return get_state()


@app.post("/api/test-isolation")
def test_isolation() -> dict[str, Any]:
    if PLATFORM.last_run is None:
        PLATFORM.run_until_approval_gate()
    try:
        PLATFORM.router.invoke(
            "DiagnosticsAgent",
            "mcp-remediation",
            "execute_approved_remediation",
            trace_id="trc-inc2026491-0214z",
            incident_id="INC-2026-491",
            action="restart_primary_db",
            approver="none",
            approval_token=None,
            diff_sha256="none",
        )
        return {"blocked": False, "message": "unexpected allow"}
    except PermissionError as exc:
        if PLATFORM.last_run is not None:
            PLATFORM.last_run.router_log = list(PLATFORM.router.call_log)
        return {"blocked": True, "message": str(exc), "state": get_state()}


@app.post("/api/supervisor/decision")
def supervisor_decision(req: DecisionRequest) -> dict[str, Any]:
    PLATFORM.resolve_supervisor_decision(decision=req.decision, approver=req.approver)
    return get_state()


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>OpsMesh — Enterprise Operations Command Center</title>
<style>
  :root {
    --bg: #070b14; --panel: #0f172a; --panel-2: #111c33; --border: #1e293b;
    --text: #e2e8f0; --muted: #94a3b8; --green: #10b981; --cyan: #38bdf8;
    --amber: #f59e0b; --red: #ef4444;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Inter", "Segoe UI", system-ui, sans-serif;
    background: radial-gradient(circle at top right, #0f1d38 0%, var(--bg) 55%);
    color: var(--text); padding: 18px 22px; min-height: 100vh;
  }
  header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 14px 20px; background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; margin-bottom: 14px;
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .dot { width: 12px; height: 12px; border-radius: 999px; background: var(--green); box-shadow: 0 0 12px var(--green); }
  h1 { font-size: 20px; font-weight: 800; letter-spacing: -0.02em; }
  .sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .actions { display: flex; gap: 10px; flex-wrap: wrap; }
  button {
    border: none; border-radius: 10px; padding: 10px 15px; font-size: 13px;
    font-weight: 700; cursor: pointer; transition: transform 0.12s ease;
  }
  button:hover { transform: translateY(-1px); }
  .btn-primary { background: #0284c7; color: #fff; }
  .btn-warn { background: #b45309; color: #fff; }
  .btn-approve { background: #059669; color: #fff; }
  .btn-reject { background: #b91c1c; color: #fff; }
  .metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 14px; }
  .metric { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 11px 14px; }
  .metric .k { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
  .metric .v { font-size: 18px; font-weight: 800; margin-top: 3px; color: #f8fafc; }
  .grid { display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px; }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 16px 18px; }
  .card h2 {
    font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--cyan);
    margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center;
  }
  .pill { font-size: 11px; padding: 3px 9px; border-radius: 999px; font-weight: 700; background: #1e293b; color: var(--text); }
  .pill-p1 { background: rgba(239,68,68,0.2); color: #fca5a5; border: 1px solid rgba(239,68,68,0.5); }
  .pill-ok { background: rgba(16,185,129,0.2); color: #6ee7b7; border: 1px solid rgba(16,185,129,0.5); }
  .pill-wait { background: rgba(245,158,11,0.2); color: #fcd34d; border: 1px solid rgba(245,158,11,0.5); }
  .timeline { display: flex; flex-direction: column; gap: 10px; }
  .step {
    background: var(--panel-2); border: 1px solid var(--border); border-left: 4px solid var(--cyan);
    border-radius: 10px; padding: 11px 13px;
  }
  .step.done { border-left-color: var(--green); }
  .step.pending { border-left-color: var(--amber); }
  .step-head { display: flex; justify-content: space-between; font-size: 13px; font-weight: 700; margin-bottom: 4px; }
  .step-body { font-size: 12.5px; color: #cbd5e1; line-height: 1.45; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }
  th { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; }
  .tag-read { color: #38bdf8; font-weight: 700; }
  .tag-write { color: #f59e0b; font-weight: 700; }
  .tag-deny { color: #ef4444; font-weight: 700; }
  pre {
    background: #050911; border: 1px solid #1e293b; border-radius: 10px; padding: 12px;
    font-family: "Cascadia Code", "JetBrains Mono", monospace; font-size: 12px;
    color: #a7f3d0; overflow-x: auto; line-height: 1.42; max-height: 255px;
  }
  .banner {
    margin-top: 10px; padding: 10px 12px; border-radius: 10px; font-size: 12.5px; font-weight: 600;
    background: rgba(239,68,68,0.14); border: 1px solid rgba(239,68,68,0.45); color: #fecaca; display: none;
  }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <span class="dot"></span>
      <div>
        <h1>OpsMesh Enterprise Operations Command Center</h1>
        <div class="sub">Port 8059 &bull; 4 Specialist Agents &bull; 3 Isolated FastMCP Servers &bull; HMAC Supervisor Gate</div>
      </div>
    </div>
    <div class="actions">
      <button id="btn-run-p1" class="btn-primary" onclick="runIncident()">1. Ingest P1 Incident (47 Alerts)</button>
      <button id="btn-test-iso" class="btn-warn" onclick="testIsolation()">2. Test Least-Privilege Guard</button>
      <button id="btn-approve" class="btn-approve" onclick="submitDecision('APPROVE')">3. Approve Remediation</button>
      <button id="btn-reject" class="btn-reject" onclick="submitDecision('REJECT')">Reject</button>
    </div>
  </header>
  <div class="metrics">
    <div class="metric"><div class="k">Active Incident</div><div id="m-inc" class="v">INC-2026-491 (Standby)</div></div>
    <div class="metric"><div class="k">Correlation Trace ID</div><div id="m-trace" class="v">awaiting ingest</div></div>
    <div class="metric"><div class="k">Token Efficiency</div><div id="m-tokens" class="v">4,860 vs 225,270 (-97.8%)</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>4-Agent Handoff Timeline <span id="status-pill" class="pill pill-p1">STANDBY</span></h2>
      <div id="timeline" class="timeline">
        <div class="step">
          <div class="step-head"><span>Awaiting P1 Alert Storm</span><span>02:14Z</span></div>
          <div class="step-body">Click "1. Ingest P1 Incident (47 Alerts)" to run TriageAgent, DiagnosticsAgent, RunbookAgent, and stage the dry-run diff at SupervisorGate.</div>
        </div>
      </div>
      <div id="iso-banner" class="banner"></div>
    </div>
    <div style="display:flex; flex-direction:column; gap:16px;">
      <div class="card">
        <h2>Least-Privilege MCP Tool Matrix <span class="pill">3 FastMCP Servers</span></h2>
        <table>
          <thead><tr><th>Agent Role</th><th>mcp-telemetry</th><th>mcp-runbooks</th><th>mcp-remediation</th></tr></thead>
          <tbody id="matrix-body"></tbody>
        </table>
      </div>
      <div class="card">
        <h2>Dry-Run Diff &amp; SHA-256 Audit Receipt <span id="receipt-pill" class="pill pill-wait">AWAITING APPROVAL</span></h2>
        <pre id="receipt-json">{ "status": "waiting_for_incident_ingest" }</pre>
      </div>
    </div>
  </div>
<script>
function badgeClass(v) { return v === "READ" ? "tag-read" : (v === "GATED WRITE" ? "tag-write" : "tag-deny"); }
function renderState(s) {
  var tbody = document.getElementById("matrix-body");
  tbody.innerHTML = (s.privilege_matrix || []).map(function(r) {
    return "<tr><td><strong>" + r.role + "</strong></td>"
      + "<td class='" + badgeClass(r.mcp_telemetry) + "'>" + r.mcp_telemetry + "</td>"
      + "<td class='" + badgeClass(r.mcp_runbooks) + "'>" + r.mcp_runbooks + "</td>"
      + "<td class='" + badgeClass(r.mcp_remediation) + "'>" + r.mcp_remediation + "</td></tr>";
  }).join("");
  if (!s.has_run) return;
  document.getElementById("m-inc").textContent = s.triage.incident_id + " (" + s.triage.severity + ")";
  document.getElementById("m-trace").textContent = s.triage.trace_id;
  document.getElementById("m-tokens").textContent = s.prompt_tokens.toLocaleString() + " tokens ($" + s.estimated_cost_usd.toFixed(2) + ")";
  var steps = [
    { cls: "done", title: "1. TriageAgent — Alert Deduplication", meta: s.triage.trace_id,
      body: "Collapsed " + s.triage.raw_alert_count + " cascading alerts across " + s.triage.affected_services.join(", ") + " into " + s.triage.deduplicated_root_incidents + " root P1 incident." },
    { cls: "done", title: "2. DiagnosticsAgent — mcp-telemetry (READ-ONLY)", meta: "lag: 14ms",
      body: s.diagnostics.diagnosis_summary },
    { cls: "done", title: "3. RunbookAgent — mcp-runbooks (READ-ONLY)", meta: s.runbook.runbook_id,
      body: "Recommended: " + s.runbook.recommended_action + " | Risk: " + s.runbook.blast_radius.risk_tier + " (~" + s.runbook.blast_radius.estimated_downtime_sec + "s downtime, reversible)." },
    { cls: s.outcome ? "done" : "pending", title: "4. SupervisorGate — mcp-remediation (POLICY-GATED WRITE)",
      meta: s.outcome ? s.outcome.decision : "HOLDING FOR APPROVAL",
      body: s.outcome
        ? ("Approver: " + s.outcome.approver + " | Post-check error rate: " + (s.outcome.post_check.error_rate_pct !== undefined ? s.outcome.post_check.error_rate_pct : "n/a") + "% | p99: " + (s.outcome.post_check.p99_latency_ms !== undefined ? s.outcome.post_check.p99_latency_ms : "n/a") + "ms")
        : ("Dry-run diff staged (SHA-256 " + s.diff_preview.diff_sha256.slice(0, 18) + "...). Human supervisor signature required.") }
  ];
  document.getElementById("timeline").innerHTML = steps.map(function(st) {
    return "<div class='step " + st.cls + "'><div class='step-head'><span>" + st.title + "</span><span>" + st.meta + "</span></div><div class='step-body'>" + st.body + "</div></div>";
  }).join("");
  var sp = document.getElementById("status-pill");
  var rp = document.getElementById("receipt-pill");
  if (s.outcome) {
    sp.className = "pill pill-ok"; sp.textContent = s.outcome.decision;
    rp.className = "pill pill-ok"; rp.textContent = "SHA-256 RECEIPT SIGNED";
    document.getElementById("receipt-json").textContent = JSON.stringify(s.outcome, null, 2);
  } else {
    sp.className = "pill pill-wait"; sp.textContent = "AWAITING SUPERVISOR";
    rp.className = "pill pill-wait"; rp.textContent = "DRY-RUN DIFF STAGED";
    document.getElementById("receipt-json").textContent = JSON.stringify(s.diff_preview, null, 2);
  }
}
async function loadState() { var r = await fetch("/api/state"); renderState(await r.json()); }
async function runIncident() { var r = await fetch("/api/run-incident", { method: "POST" }); renderState(await r.json()); }
async function testIsolation() {
  var r = await fetch("/api/test-isolation", { method: "POST" });
  var d = await r.json();
  var b = document.getElementById("iso-banner");
  b.style.display = "block";
  b.textContent = "LEAST-PRIVILEGE GUARD TRIGGERED: " + d.message;
  if (d.state) renderState(d.state);
}
async function submitDecision(decision) {
  var r = await fetch("/api/supervisor/decision", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision: decision, approver: "sre-oncall-lead" })
  });
  renderState(await r.json());
}
loadState();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(DASHBOARD_HTML)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8059, log_level="warning")
