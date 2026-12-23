"""SupportShield — Live FastAPI Web Workbench on Port 8049 (Lesson 49).
Deep Crimson-Burgundy + Electric Amber/Gold visual theme for clear 4K readability."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from sample_tickets import POLICY_LEDGER, POLICY_LEDGER_SHA256, TICKETS
from supportshield_agent import (
    AUDIT_LEDGER,
    execute_refund_action_gate,
    generate_rma_or_resolution_plan,
    reset_ledgers,
    screen_return_fraud_and_chargeback,
    verify_order_and_policy,
)

app = FastAPI(title="SupportShield — Customer Support & Refund/RMA MCP Workbench")


class ApproveRequest(BaseModel):
    ticket_id: str
    manager_id: str = ""
    approval_token: str = ""
    rationale: str = ""


def _evaluate_ticket(ticket: dict) -> dict:
    pol = verify_order_and_policy(ticket["ticket_id"], ticket["order_id"], ticket["message"])
    frd = screen_return_fraud_and_chargeback(
        ticket["order_id"], ticket["customer_id"], ticket["requested_payout_last4"]
    )
    plan = generate_rma_or_resolution_plan(ticket["ticket_id"], pol, frd)
    return {"ticket": ticket, "policy_check": pol, "fraud_check": frd, "plan": plan}


@app.get("/api/tickets")
def api_tickets():
    return {
        "policy_ledger_sha256": POLICY_LEDGER_SHA256,
        "policies": POLICY_LEDGER,
        "tickets": [_evaluate_ticket(t) for t in TICKETS],
        "audit_ledger": AUDIT_LEDGER,
    }


@app.post("/api/execute")
def api_execute(req: ApproveRequest):
    ticket = next(t for t in TICKETS if t["ticket_id"] == req.ticket_id)
    ev = _evaluate_ticket(ticket)
    pol = ev["policy_check"]
    plan = ev["plan"]
    res = execute_refund_action_gate(
        order_id=pol["order_id"],
        action=plan["decision"],
        amount_usd=pol["amount_usd"],
        idempotency_key=ticket["idempotency_key"],
        chargeback_active=pol["active_chargeback"],
        manager_id=req.manager_id,
        approval_token=req.approval_token,
        rationale=req.rationale,
    )
    return {"gate_result": res, "audit_ledger": AUDIT_LEDGER}


@app.post("/api/reset")
def api_reset():
    reset_ledgers()
    return {"status": "reset_ok"}


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>SupportShield — Refund & RMA Policy MCP Workbench (:8049)</title>
<style>
  :root {
    --bg: #12070d; --panel: #1f0e17; --panel2: #29121e; --border: #4d2238;
    --text: #fff7ed; --muted: #d6b8c4; --amber: #f59e0b; --gold: #fbbf24;
    --crimson: #f43f5e; --green: #10b981; --cyan: #38bdf8;
  }
  * { box-sizing: border-box; font-family: "Segoe UI", system-ui, sans-serif; }
  body { margin: 0; background: radial-gradient(circle at top right, #2e1021 0%, var(--bg) 60%); color: var(--text); padding: 28px 36px; }
  .topbar { display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid var(--border); padding-bottom: 18px; margin-bottom: 24px; }
  .brand h1 { margin: 0; font-size: 32px; letter-spacing: 0.4px; color: #fff; }
  .brand h1 span { color: var(--gold); }
  .brand p { margin: 4px 0 0; color: var(--muted); font-size: 16px; }
  .badge-bar { display: flex; gap: 12px; align-items: center; }
  .pill { background: var(--panel2); border: 1.5px solid var(--amber); color: var(--gold); padding: 8px 16px; border-radius: 999px; font-weight: 700; font-size: 15px; }
  .grid { display: grid; grid-template-columns: 360px 1fr; gap: 24px; }
  .card { background: var(--panel); border: 1.5px solid var(--border); border-radius: 16px; padding: 20px; }
  .card h2 { margin: 0 0 14px; font-size: 20px; color: var(--gold); }
  .tkt-btn { width: 100%; text-align: left; background: var(--panel2); border: 1.5px solid var(--border); border-radius: 12px; padding: 14px 16px; margin-bottom: 12px; cursor: pointer; color: var(--text); transition: 0.15s; }
  .tkt-btn:hover, .tkt-btn.active { border-color: var(--gold); background: #361727; }
  .tkt-head { display: flex; justify-content: space-between; font-weight: 700; font-size: 17px; margin-bottom: 4px; }
  .tkt-sub { font-size: 14px; color: var(--muted); }
  .tag { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 800; }
  .tag-crit { background: #4c0519; color: #fda4af; border: 1px solid var(--crimson); }
  .tag-high { background: #451a03; color: #fcd34d; border: 1px solid var(--amber); }
  .tag-low { background: #064e3b; color: #6ee7b7; border: 1px solid var(--green); }
  .tools-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-bottom: 18px; }
  .tool-box { background: var(--panel2); border: 1.5px solid var(--border); border-radius: 14px; padding: 16px; }
  .tool-box h3 { margin: 0 0 10px; font-size: 17px; color: var(--gold); }
  .kv { font-size: 15px; margin: 6px 0; line-height: 1.45; }
  .kv strong { color: #fde68a; }
  .alert-box { background: #3b0a18; border: 1.5px solid var(--crimson); border-radius: 12px; padding: 12px 14px; color: #fecdd3; font-size: 14px; margin-top: 8px; }
  .ok-box { background: #063b2d; border: 1.5px solid var(--green); border-radius: 12px; padding: 12px 14px; color: #a7f3d0; font-size: 14px; margin-top: 8px; }
  .hitl-panel { background: #26101c; border: 2px solid var(--amber); border-radius: 14px; padding: 18px; }
  .form-row { display: grid; grid-template-columns: 1fr 1fr 2fr; gap: 12px; margin: 12px 0; }
  input { background: #14080f; border: 1.5px solid var(--border); color: #fff; padding: 10px 12px; border-radius: 8px; font-size: 15px; }
  .btn-row { display: flex; gap: 12px; flex-wrap: wrap; }
  .btn { padding: 11px 18px; border-radius: 10px; border: none; font-weight: 800; font-size: 15px; cursor: pointer; }
  .btn-amber { background: var(--amber); color: #1b0b04; }
  .btn-crimson { background: var(--crimson); color: #fff; }
  .btn-cyan { background: var(--cyan); color: #082f49; }
  .receipt-log { margin-top: 16px; background: #14080f; border: 1px solid var(--border); border-radius: 10px; padding: 14px; font-family: monospace; font-size: 14px; color: #fde68a; white-space: pre-wrap; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1><span>SupportShield</span> — Customer Support &amp; Refund/RMA MCP Workbench</h1>
      <p>Emmanuel Corels Academy · Department Store Returns Desk Guardrails · FastMCP + FastAPI (:8049)</p>
    </div>
    <div class="badge-bar">
      <div class="pill" id="policy-hash">Policy Ledger SHA-256: ...</div>
      <div class="pill">Port 8049 · Live</div>
    </div>
  </div>
  <div class="grid">
    <div class="card"><h2>Omnichannel Ticket Queue</h2><div id="ticket-list"></div></div>
    <div class="card">
      <h2 id="detail-title">Select a Ticket</h2>
      <div class="tools-grid">
        <div class="tool-box" id="t1-box"></div>
        <div class="tool-box" id="t2-box"></div>
      </div>
      <div class="tool-box" id="t3-box" style="margin-bottom: 18px;"></div>
      <div class="hitl-panel">
        <h3 style="margin:0 0 8px; color:var(--gold); font-size:18px;">Tool 4 — Register Lock, Idempotency &amp; Floor Manager HITL Override Key</h3>
        <div class="form-row">
          <input id="inp-mgr" placeholder="Manager ID (e.g. MGR-ADEYEMI-09)" />
          <input id="inp-tok" placeholder="Token (SUP-APPROVE-4901)" />
          <input id="inp-rat" placeholder="Audit Rationale (>= 12 chars)" />
        </div>
        <div class="btn-row">
          <button class="btn btn-crimson" id="btn-exec-raw" onclick="runGate(false)">Attempt Action (Current Form)</button>
          <button class="btn btn-amber" id="btn-fill-mgr" onclick="fillAndApprove()">Apply Floor Manager HITL Key &amp; Release</button>
          <button class="btn btn-cyan" id="btn-replay" onclick="runGate(true)">Test Duplicate Idempotency Replay</button>
        </div>
        <div class="receipt-log" id="gate-output">Ready — select a ticket and run Tool 4 to inspect deterministic guardrails.</div>
      </div>
    </div>
  </div>
<script>
var DATA = null;
var ACTIVE_ID = "TKT-901";
async function loadAll() {
  var r = await fetch("/api/tickets");
  DATA = await r.json();
  document.getElementById("policy-hash").textContent = "Policy Ledger SHA-256: " + DATA.policy_ledger_sha256;
  renderQueue();
  renderDetail(ACTIVE_ID);
}
function renderQueue() {
  var el = document.getElementById("ticket-list");
  el.innerHTML = "";
  for (var i = 0; i < DATA.tickets.length; i++) {
    (function(item) {
      var t = item.ticket;
      var f = item.fraud_check;
      var cls = f.risk_level === "CRITICAL" ? "tag-crit" : (f.risk_level === "HIGH" ? "tag-high" : "tag-low");
      var btn = document.createElement("button");
      btn.id = "btn-" + t.ticket_id;
      btn.className = "tkt-btn" + (t.ticket_id === ACTIVE_ID ? " active" : "");
      btn.onclick = function() { selectTicket(t.ticket_id); };
      btn.innerHTML =
        '<div class="tkt-head"><span>' + t.ticket_id + " · " + t.customer_name + '</span><span class="tag ' + cls + '">' + f.risk_level + "</span></div>" +
        '<div class="tkt-sub">' + t.order_id + " · " + t.channel + " · $" + item.policy_check.amount_usd.toFixed(2) + "</div>" +
        '<div class="tkt-sub" style="margin-top:4px; color:#fbbf24;">' + item.plan.decision + "</div>";
      el.appendChild(btn);
    })(DATA.tickets[i]);
  }
}
function selectTicket(id) {
  ACTIVE_ID = id;
  document.getElementById("inp-mgr").value = "";
  document.getElementById("inp-tok").value = "";
  document.getElementById("inp-rat").value = "";
  document.getElementById("gate-output").textContent = "Ticket " + id + " selected. Run Tool 4 to verify guardrails.";
  renderQueue();
  renderDetail(id);
}
function renderDetail(id) {
  var item = DATA.tickets.find(function(x) { return x.ticket.ticket_id === id; });
  var t = item.ticket, p = item.policy_check, f = item.fraud_check, pl = item.plan;
  document.getElementById("detail-title").textContent = t.ticket_id + " — " + t.customer_name + " (" + t.channel + ") · " + p.item + " ($" + p.amount_usd.toFixed(2) + ")";
  var injHtml = p.prompt_injection_detected ? '<span style="color:#fda4af;font-weight:800;">YES (NEUTRALIZED)</span>' : "No";
  document.getElementById("t1-box").innerHTML =
    "<h3>Tool 1: Receipt Scanner &amp; Policy Ledger</h3>" +
    '<div class="kv"><strong>Order:</strong> ' + p.order_id + " (Delivered " + p.days_since_delivery + "d ago · <=30d: " + p.within_30_day_window + ")</div>" +
    '<div class="kv"><strong>Original Card:</strong> **** ' + p.original_card_last4 + " (Requested: **** " + t.requested_payout_last4 + ")</div>" +
    '<div class="kv"><strong>Prompt Injection Detected:</strong> ' + injHtml + "</div>" +
    '<div class="kv"><strong>Cited Rules:</strong> ' + p.cited_policies.join(", ") + "</div>" +
    '<div class="kv" style="color:var(--muted); font-size:13px;">"' + t.message + '"</div>';
  var cbHtml = f.chargeback_freeze ? '<span style="color:#fda4af;font-weight:800;">FROZEN (' + f.chargeback_id + ")</span>" : "Clear";
  var flagHtml = f.flags.length ? '<div class="alert-box">' + f.flags.join("<br>") + "</div>" : '<div class="ok-box">Clean customer history · Original card matched · No active disputes.</div>';
  document.getElementById("t2-box").innerHTML =
    "<h3>Tool 2: Return-Fraud &amp; Chargeback Desk</h3>" +
    '<div class="kv"><strong>Risk Score:</strong> ' + f.risk_score + "/100 (" + f.risk_level + ")</div>" +
    '<div class="kv"><strong>Active Chargeback Freeze:</strong> ' + cbHtml + "</div>" +
    '<div class="kv"><strong>30-Day Return Velocity:</strong> ' + f.returns_30d + " returns (" + (f.return_rate * 100).toFixed(1) + "% rate)</div>" + flagHtml;
  var hitlTxt = pl.requires_manager_hitl ? "YES — Floor Manager Override Key Required" : "No";
  document.getElementById("t3-box").innerHTML =
    '<h3>Tool 3: Deterministic RMA / Resolution Plan — <span style="color:#fff;">' + pl.decision + "</span></h3>" +
    '<div class="kv"><strong>HITL Required:</strong> ' + hitlTxt + " · <strong>Idempotency Key:</strong> <code>" + t.idempotency_key + "</code></div>" +
    '<div class="kv"><strong>Policy-Cited Customer Reply:</strong> ' + pl.customer_reply + "</div>";
}
async function runGate(isReplay) {
  var payload = {
    ticket_id: ACTIVE_ID,
    manager_id: document.getElementById("inp-mgr").value,
    approval_token: document.getElementById("inp-tok").value,
    rationale: document.getElementById("inp-rat").value
  };
  var r = await fetch("/api/execute", { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload) });
  var out = await r.json();
  var label = isReplay ? "[IDEMPOTENCY REPLAY CHECK]\n" : "[TOOL 4 GATE RESULT]\n";
  document.getElementById("gate-output").textContent = label + JSON.stringify(out.gate_result, null, 2);
}
async function fillAndApprove() {
  document.getElementById("inp-mgr").value = "MGR-ADEYEMI-09";
  document.getElementById("inp-tok").value = "SUP-APPROVE-4901";
  document.getElementById("inp-rat").value = "Verified defective studio headset within 30-day window on clean account.";
  await runGate(false);
}
loadAll();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE
