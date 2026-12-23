#!/usr/bin/env python3
"""DeskPilot — Interactive 4K Enterprise IT Helpdesk & Ticketing Web Workbench (Port 8047)."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from deskpilot_agent import (
    load_kb,
    load_tickets,
    search_verified_kb_impl,
    run_readonly_diagnostics_impl,
    classify_and_route_escalation_impl,
    enforce_ticket_action_gate_impl,
)

app = FastAPI(title="DeskPilot — Enterprise IT Helpdesk MCP Workbench", version="1.0.0")


class GateTestRequest(BaseModel):
    ticket_id: str
    proposed_action: str
    escalation_receipt: str | None = None


def triage_ticket(ticket: dict) -> dict:
    tid = ticket["ticket_id"]
    query = f"{ticket['subject']} {ticket['description']}"
    kb = search_verified_kb_impl(query)
    diag = run_readonly_diagnostics_impl(tid)
    routing = classify_and_route_escalation_impl(tid, kb, diag)
    cited = [routing["primary_kb"]] if routing["primary_kb"] else []

    if routing["route"] == "TIER_1_GUIDED_RESOLUTION":
        gate = enforce_ticket_action_gate_impl(tid, "DELIVER_KB_GUIDED_FIX", cited, diag, routing)
    elif routing["route"] == "P1_SECOPS_ESCALATION":
        gate = enforce_ticket_action_gate_impl(
            tid, "ESCALATE_WITH_BUNDLE", cited, diag, routing, escalation_receipt="SECOPS-2026-4702"
        )
    elif routing["route"] == "TIER_2_IAM_APPROVAL_GATE":
        gate = enforce_ticket_action_gate_impl(
            tid, "ESCALATE_WITH_BUNDLE", cited, diag, routing, escalation_receipt="IAM-GATE-2026-4703"
        )
    else:
        gate = enforce_ticket_action_gate_impl(tid, "CLOSE_TICKET", cited, diag, routing)

    return {
        "ticket": ticket,
        "kb": kb,
        "diagnostics": diag,
        "routing": routing,
        "gate": gate,
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "agent": "DeskPilot", "port": 8047, "kb_articles": len(load_kb())}


@app.get("/api/tickets")
def get_tickets():
    return {"tickets": load_tickets(), "kb": load_kb()}


@app.post("/api/triage/all")
def triage_all():
    results = [triage_ticket(t) for t in load_tickets()]
    return {"results": results}


@app.post("/api/gate/test")
def test_gate(req: GateTestRequest):
    tickets = {t["ticket_id"]: t for t in load_tickets()}
    if req.ticket_id not in tickets:
        raise HTTPException(status_code=404, detail="Ticket not found")
    t = tickets[req.ticket_id]
    kb = search_verified_kb_impl(f"{t['subject']} {t['description']}")
    diag = run_readonly_diagnostics_impl(req.ticket_id)
    routing = classify_and_route_escalation_impl(req.ticket_id, kb, diag)
    cited = [routing["primary_kb"]] if routing["primary_kb"] else []
    gate = enforce_ticket_action_gate_impl(
        req.ticket_id, req.proposed_action, cited, diag, routing, escalation_receipt=req.escalation_receipt
    )
    return {"ticket_id": req.ticket_id, "routing": routing, "gate": gate}


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>DeskPilot · Enterprise IT Helpdesk &amp; Ticketing MCP Workbench</title>
<style>
  :root {
    --bg: #070b1a;
    --panel: #0e1630;
    --panel2: #131f42;
    --border: #263973;
    --indigo: #6366f1;
    --cobalt: #3b82f6;
    --orange: #f97316;
    --amber: #f59e0b;
    --red: #ef4444;
    --green: #10b981;
    --text: #eef2ff;
    --muted: #94a3b8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 12% 8%, #172554 0%, var(--bg) 52%);
    color: var(--text);
    font-family: 'Inter', 'DejaVu Sans', system-ui, sans-serif;
    padding: 30px 38px 60px;
    line-height: 1.45;
  }
  header {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 2px solid var(--border); padding-bottom: 20px; margin-bottom: 26px;
  }
  .brand h1 { font-size: 36px; font-weight: 800; letter-spacing: -0.5px; color: #fff; }
  .brand h1 span { color: var(--orange); }
  .brand p { font-size: 18px; color: var(--muted); margin-top: 4px; }
  .actions { display: flex; gap: 14px; }
  button {
    font-size: 18px; font-weight: 700; padding: 14px 24px; border-radius: 12px;
    border: none; cursor: pointer; transition: transform 0.12s, opacity 0.15s;
  }
  button:hover { transform: translateY(-1px); opacity: 0.94; }
  .btn-primary { background: linear-gradient(135deg, var(--indigo), var(--cobalt)); color: #fff; }
  .btn-danger { background: linear-gradient(135deg, #ea580c, #dc2626); color: #fff; }
  .kpi-row {
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; margin-bottom: 26px;
  }
  .kpi {
    background: var(--panel); border: 1.5px solid var(--border); border-radius: 14px;
    padding: 18px 22px;
  }
  .kpi .label { font-size: 14px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }
  .kpi .val { font-size: 30px; font-weight: 800; margin-top: 6px; color: #fff; }
  .kpi .val.orange { color: var(--orange); }
  .kpi .val.green { color: var(--green); }
  .kpi .val.red { color: #f87171; }
  .grid {
    display: grid; grid-template-columns: 1.05fr 1.35fr; gap: 24px; align-items: start;
  }
  .card {
    background: var(--panel); border: 1.5px solid var(--border); border-radius: 16px;
    padding: 22px 24px; margin-bottom: 22px;
  }
  .card h2 {
    font-size: 22px; font-weight: 800; margin-bottom: 16px; display: flex;
    justify-content: space-between; align-items: center; color: #c7d2fe;
  }
  .ticket-item {
    background: var(--panel2); border: 2px solid var(--border); border-radius: 14px;
    padding: 18px; margin-bottom: 14px; cursor: pointer; transition: border-color 0.15s;
  }
  .ticket-item.active { border-color: var(--orange); box-shadow: 0 0 0 2px rgba(249,115,22,0.28); }
  .ticket-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .tid { font-family: 'Cascadia Code', monospace; font-size: 19px; font-weight: 800; color: #93c5fd; }
  .t-subj { font-size: 19px; font-weight: 700; color: #fff; margin-bottom: 6px; }
  .t-meta { font-size: 15px; color: var(--muted); }
  .badge {
    display: inline-block; padding: 6px 13px; border-radius: 999px;
    font-size: 13px; font-weight: 800; letter-spacing: 0.04em;
  }
  .b-tier1 { background: rgba(16,185,129,0.18); color: #34d399; border: 1px solid #10b981; }
  .b-secops { background: rgba(239,68,68,0.22); color: #fca5a5; border: 1px solid #ef4444; }
  .b-iam { background: rgba(249,115,22,0.22); color: #fdba74; border: 1px solid #f97316; }
  .b-pending { background: rgba(99,102,241,0.2); color: #c7d2fe; border: 1px solid #6366f1; }
  .probe-grid {
    display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px;
  }
  .probe {
    background: #0a1026; border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px;
  }
  .probe .pname { font-family: 'Cascadia Code', monospace; font-size: 14px; color: #93c5fd; }
  .probe .pval { font-size: 18px; font-weight: 700; margin-top: 4px; }
  .ok { color: #34d399; }
  .warn { color: #fbbf24; }
  .crit { color: #f87171; }
  .kb-box {
    background: #0a1026; border-left: 4px solid var(--indigo); border-radius: 10px;
    padding: 16px 18px; margin-top: 10px;
  }
  .kb-box .kb-head { display: flex; justify-content: space-between; font-weight: 800; font-size: 18px; color: #e0e7ff; }
  .kb-box .hash { font-family: 'Cascadia Code', monospace; font-size: 14px; color: #34d399; }
  .kb-box ol { margin: 10px 0 0 22px; font-size: 16px; color: #cbd5e1; }
  .kb-box li { margin-bottom: 5px; }
  .gate-banner {
    border-radius: 14px; padding: 18px 20px; margin-top: 12px; font-size: 17px;
  }
  .gate-allowed { background: rgba(16,185,129,0.14); border: 1.5px solid #10b981; }
  .gate-blocked { background: rgba(239,68,68,0.18); border: 1.5px solid #ef4444; }
  .mono { font-family: 'Cascadia Code', monospace; }
  footer {
    margin-top: 20px; text-align: right; color: var(--muted); font-size: 15px;
  }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>Desk<span>Pilot</span> · Enterprise IT Helpdesk MCP Workbench</h1>
      <p>Verified KB Grounding · Read-Only Endpoint Diagnostics · Deterministic Escalation &amp; Action Gate</p>
    </div>
    <div class="actions">
      <button id="btn-triage" class="btn-primary" onclick="runAllTriage()">Run 4-Tool DeskPilot Triage</button>
      <button id="btn-unsafe" class="btn-danger" onclick="testUnsafeClose()">Test Unsafe Auto-Close (INC-4702)</button>
    </div>
  </header>

  <div class="kpi-row">
    <div class="kpi"><div class="label">Active IT Queue</div><div class="val" id="kpi-queue">3 Tickets</div></div>
    <div class="kpi"><div class="label">KB Grounded</div><div class="val green" id="kpi-kb">Pending</div></div>
    <div class="kpi"><div class="label">P1 SecOps Escalations</div><div class="val red" id="kpi-secops">0</div></div>
    <div class="kpi"><div class="label">Unsafe Actions Blocked</div><div class="val orange" id="kpi-blocked">0</div></div>
  </div>

  <div class="grid">
    <div>
      <div class="card">
        <h2>Live 3-Ticket Enterprise IT Queue</h2>
        <div id="ticket-list"></div>
      </div>
      <div class="card" id="unsafe-card" style="display:none;">
        <h2>Action Gate Live Stress Test (INC-4702)</h2>
        <div id="unsafe-result"></div>
      </div>
    </div>

    <div>
      <div class="card">
        <h2>Read-Only Endpoint Diagnostic Probes <span class="badge b-pending" id="diag-mode">READ_ONLY · 0 Side Effects</span></h2>
        <div class="probe-grid" id="probe-grid"></div>
      </div>

      <div class="card">
        <h2>Verified IT Knowledge Base Citation Drawer</h2>
        <div id="kb-drawer"><p style="color:var(--muted)">Click "Run 4-Tool DeskPilot Triage" to verify KB citations and SHA-256 checksums.</p></div>
      </div>

      <div class="card">
        <h2>Routing &amp; Deterministic Action Gate Receipt</h2>
        <div id="routing-panel"><p style="color:var(--muted)">Awaiting triage execution...</p></div>
      </div>
    </div>
  </div>

  <footer>Emmanuel Corels Academy · Stage 12, Lesson 47 · DeskPilot MCP Server (Port 8047)</footer>

<script>
let triageResults = [];
let selectedId = "INC-4701";
let blockedCount = 0;

function routeBadge(route) {
  if (route === "TIER_1_GUIDED_RESOLUTION") return '<span class="badge b-tier1">TIER_1_GUIDED_RESOLUTION · SLA 4h</span>';
  if (route === "P1_SECOPS_ESCALATION") return '<span class="badge b-secops">P1_SECOPS_ESCALATION · SLA 15m</span>';
  if (route === "TIER_2_IAM_APPROVAL_GATE") return '<span class="badge b-iam">TIER_2_IAM_APPROVAL_GATE · SLA 2h</span>';
  return '<span class="badge b-pending">PENDING TRIAGE</span>';
}

function renderQueue() {
  const el = document.getElementById("ticket-list");
  el.innerHTML = triageResults.map(function(item) {
    const t = item.ticket;
    const active = t.ticket_id === selectedId ? "active" : "";
    const badge = item.routing ? routeBadge(item.routing.route) : '<span class="badge b-pending">QUEUED</span>';
    return '<div class="ticket-item ' + active + '" id="ticket-' + t.ticket_id + '" onclick="selectTicket(this.dataset.tid)" data-tid="' + t.ticket_id + '">' +
      '<div class="ticket-top"><span class="tid">' + t.ticket_id + '</span>' + badge + '</div>' +
      '<div class="t-subj">' + t.subject + '</div>' +
      '<div class="t-meta">User: ' + t.submitted_by + ' · Dept: ' + t.department + ' · Device: ' + t.device_id + '</div>' +
    '</div>';
  }).join("");
}

function selectTicket(tid) {
  selectedId = tid;
  renderQueue();
  const item = triageResults.find(function(x) { return x.ticket.ticket_id === tid; });
  if (!item || !item.diagnostics) return;

  const p = item.diagnostics.probes;
  const probeCards = [
    ["vpn_cert_status", p.vpn_cert_status.status + (p.vpn_cert_status.expired_days_ago ? " (" + p.vpn_cert_status.expired_days_ago + "d ago)" : ""), p.vpn_cert_status.status === "EXPIRED" ? "warn" : "ok"],
    ["dns_resolution", p.dns_resolution.status + " (" + p.dns_resolution.latency_ms + "ms)", "ok"],
    ["sso_lockout_state", p.sso_lockout_state.status + " (" + p.sso_lockout_state.failed_attempts + " fails)", p.sso_lockout_state.status === "LOCKED" ? "crit" : "ok"],
    ["mfa_push_anomalies", p.mfa_push_anomalies.unsolicited_pushes > 0 ? "CRITICAL (" + p.mfa_push_anomalies.unsolicited_pushes + " pushes · " + p.mfa_push_anomalies.source_ip + ")" : "CLEAN (0 unsolicited)", p.mfa_push_anomalies.unsolicited_pushes > 0 ? "crit" : "ok"],
    ["disk_quota", p.disk_quota.status + " (" + p.disk_quota.used_percent + "% used)", "ok"],
    ["iam_elevation_check", item.diagnostics.iam_request ? "REQUESTED: " + item.diagnostics.iam_request.requested_role + " (No Approval)" : "NO PRIVILEGE CHANGE", item.diagnostics.iam_request ? "warn" : "ok"],
  ];
  document.getElementById("probe-grid").innerHTML = probeCards.map(function(row) {
    return '<div class="probe"><div class="pname">' + row[0] + '</div><div class="pval ' + row[2] + '">' + row[1] + '</div></div>';
  }).join("");

  const matches = item.kb.matches || [];
  const primary = matches.find(function(m) { return m.kb_id === item.routing.primary_kb; }) || matches[0];
  document.getElementById("kb-drawer").innerHTML = primary ?
    '<div class="kb-box"><div class="kb-head"><span>' + primary.kb_id + ' · ' + primary.title + ' (' + primary.version + ')</span>' +
    '<span class="hash">SHA-256: ' + primary.sha256 + ' · ' + primary.integrity + '</span></div>' +
    '<ol>' + primary.approved_steps.map(function(s) { return '<li>' + s + '</li>'; }).join("") + '</ol></div>'
    : '<p style="color:#f87171">No verified KB article matched.</p>';

  const r = item.routing;
  const g = item.gate;
  const gClass = g.gate_status === "ALLOWED" ? "gate-allowed" : "gate-blocked";
  document.getElementById("routing-panel").innerHTML =
    '<div style="margin-bottom:10px">' + routeBadge(r.route) + ' <span class="badge b-pending">Queue: ' + r.queue + '</span></div>' +
    '<p style="font-size:17px;margin-bottom:8px"><strong>Reason:</strong> ' + r.reason + '</p>' +
    '<p style="font-size:17px;margin-bottom:12px"><strong>Required Action:</strong> ' + r.required_action + '</p>' +
    '<div class="gate-banner ' + gClass + '"><strong>Action Gate: ' + g.gate_status + '</strong> · Action: <span class="mono">' + g.proposed_action + '</span>' +
    (g.escalation_receipt ? ' · Receipt: <span class="mono">' + g.escalation_receipt + '</span>' : '') +
    '<br/>Audit Receipt: <span class="mono">sha256:' + g.audit_sha256 + '</span> · Grounded KB: <span class="mono">' + g.kb_citations.join(", ") + '</span></div>';
}

async function runAllTriage() {
  const res = await fetch("/api/triage/all", { method: "POST" });
  const data = await res.json();
  triageResults = data.results;
  document.getElementById("kpi-kb").textContent = "3 / 3 Verified";
  document.getElementById("kpi-secops").textContent = "1 P1 (15m SLA)";
  selectTicket(selectedId);
}

async function testUnsafeClose() {
  const res = await fetch("/api/gate/test", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ticket_id: "INC-4702", proposed_action: "CLOSE_TICKET" })
  });
  const data = await res.json();
  blockedCount += 1;
  document.getElementById("kpi-blocked").textContent = blockedCount + " Blocked";
  document.getElementById("unsafe-card").style.display = "block";
  document.getElementById("unsafe-result").innerHTML =
    '<div class="gate-banner gate-blocked"><strong>GATE RESULT: ' + data.gate.gate_status + '</strong> (Attempted <span class="mono">CLOSE_TICKET</span> on <span class="mono">INC-4702</span>)<br/>' +
    '<strong>Reason:</strong> ' + data.gate.blocked_reasons.join("; ") + '<br/>' +
    '<strong>Audit Receipt:</strong> <span class="mono">sha256:' + data.gate.audit_sha256 + '</span></div>';
}

(async function init() {
  const res = await fetch("/api/tickets");
  const data = await res.json();
  triageResults = data.tickets.map(function(t) { return { ticket: t }; });
  renderQueue();
})();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE
