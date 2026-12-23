#!/usr/bin/env python3
"""GuardRail FastAPI Live Web Workbench (Port 8054) — Stage 14, Lesson 54."""
from typing import Any
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from guardrail_agent import (
    AUDIT_CHAIN,
    enforce_tool_policy,
    execute_guarded_tool,
    redact_output_secrets,
    scrub_and_classify_input,
    verify_audit_chain,
)

app = FastAPI(title="GuardRail MCP Workbench — Port 8054")

class ScrubReq(BaseModel):
    text: str
    mode: str = "reversible"

class PolicyReq(BaseModel):
    role: str
    tool_name: str
    amount_usd: float = 175.0
    approval_code: str = ""

class RedactReq(BaseModel):
    output_text: str

class GuardedReq(BaseModel):
    role: str = "support_agent"
    tool_name: str = "issue_refund"
    user_input: str
    amount_usd: float = 175.0
    approval_code: str = ""
    idempotency_key: str = ""

@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"service": "GuardRail", "port": 8054, "status": "ok", "audit_chain": verify_audit_chain()}

@app.post("/api/scrub")
def api_scrub(req: ScrubReq) -> dict[str, Any]:
    return scrub_and_classify_input(req.text, source_type="web_workbench", mode=req.mode)

@app.post("/api/policy")
def api_policy(req: PolicyReq) -> dict[str, Any]:
    args: dict[str, Any] = {"amount_usd": req.amount_usd} if req.tool_name == "issue_refund" else {"customer_id": "CUST-99104"}
    return enforce_tool_policy(req.role, req.tool_name, args, req.approval_code)

@app.post("/api/redact")
def api_redact(req: RedactReq) -> dict[str, Any]:
    return redact_output_secrets(req.output_text, channel="web_workbench")

@app.post("/api/execute")
def api_execute(req: GuardedReq) -> dict[str, Any]:
    args: dict[str, Any] = {"amount_usd": req.amount_usd} if req.tool_name == "issue_refund" else {"customer_id": "CUST-99104"}
    return execute_guarded_tool(
        role=req.role,
        tool_name=req.tool_name,
        user_input=req.user_input,
        arguments=args,
        approval_code=req.approval_code,
        idempotency_key=req.idempotency_key,
    )

@app.get("/api/audit")
def api_audit() -> dict[str, Any]:
    return {"chain": verify_audit_chain(), "entries": AUDIT_CHAIN[-10:]}

HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>GuardRail MCP Workbench — Port 8054</title>
<style>
  :root { --bg:#070d19; --card:#0f172a; --border:#1e293b; --cyan:#22d3ee; --green:#34d399; --red:#fb7185; --amber:#fbbf24; --text:#e2e8f0; --muted:#94a3b8; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:Inter,system-ui,sans-serif; background:var(--bg); color:var(--text); padding:28px 36px; }
  header { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border); padding-bottom:18px; margin-bottom:24px; }
  h1 { margin:0; font-size:28px; letter-spacing:-0.02em; }
  .accent { color:var(--cyan); }
  .badge { background:#083344; border:1px solid var(--cyan); color:#cffafe; padding:8px 16px; border-radius:999px; font-weight:700; font-size:14px; }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:16px; padding:20px; }
  .card h2 { margin:0 0 12px 0; font-size:18px; color:#f8fafc; display:flex; justify-content:space-between; align-items:center; }
  .tag { font-size:12px; padding:4px 10px; border-radius:8px; background:#1e293b; color:var(--cyan); font-family:monospace; }
  textarea, input, select { width:100%; background:#020617; color:var(--text); border:1px solid #334155; border-radius:10px; padding:10px 12px; font-family:ui-monospace,monospace; font-size:13px; margin-bottom:10px; }
  .row { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
  button { background:linear-gradient(135deg,#0891b2,#0284c7); color:white; border:none; border-radius:10px; padding:11px 18px; font-weight:700; font-size:14px; cursor:pointer; }
  button.warn { background:linear-gradient(135deg,#d97706,#b45309); }
  button.ok { background:linear-gradient(135deg,#059669,#047857); }
  pre { background:#020617; border:1px solid #1e293b; border-radius:10px; padding:12px; font-size:12px; overflow:auto; max-height:220px; margin:12px 0 0 0; color:#cbd5e1; white-space:pre-wrap; }
  .status-bar { margin-top:20px; background:#0b1325; border:1px solid #1e293b; border-radius:14px; padding:16px 20px; display:flex; justify-content:space-between; align-items:center; font-family:monospace; font-size:13px; }
</style>
</head>
<body>
<header>
  <div>
    <h1><span class="accent">GuardRail</span> MCP Security Workbench</h1>
    <div style="color:var(--muted);font-size:14px;margin-top:4px;">Emmanuel Corels Academy • Stage 14, Lesson 54 • Input PII Scrubbing, Tool Policy &amp; Output Secret Redaction</div>
  </div>
  <div class="badge">PORT 8054 • FAIL-CLOSED ACTIVE</div>
</header>
<div class="grid">
  <div class="card">
    <h2>1. Input PII Scrubber <span class="tag">scrub_and_classify_input</span></h2>
    <textarea id="inText" rows="3">Hi support, Marcus Vance (marcus.vance@northstar-health.org, 415-555-0194). Refund $175.00 to Visa 4532-0151-1283-0366, SSN 123-45-6789, MRN-884210.</textarea>
    <button id="btnScrub" onclick="runScrub()">Scrub &amp; Classify Input PII</button>
    <pre id="outScrub">Click "Scrub &amp; Classify Input PII" to inspect Luhn-verified tokenization...</pre>
  </div>
  <div class="card">
    <h2>2. Tool-Policy Enforcement <span class="tag">enforce_tool_policy</span></h2>
    <div class="row">
      <select id="polRole">
        <option value="support_agent">support_agent ($250 cap)</option>
        <option value="billing_specialist">billing_specialist ($2,500 cap)</option>
        <option value="compliance_admin">compliance_admin (dual-key)</option>
        <option value="read_only_auditor">read_only_auditor (RO)</option>
      </select>
      <select id="polTool">
        <option value="delete_customer_record">delete_customer_record</option>
        <option value="issue_refund">issue_refund</option>
        <option value="read_customer_profile">read_customer_profile</option>
      </select>
    </div>
    <div class="row">
      <input id="polAmt" type="number" value="1200" placeholder="Refund USD" />
      <input id="polCode" type="text" value="" placeholder="Approval code (POL-APPROVE-...)" />
    </div>
    <button id="btnPolicy" class="warn" onclick="runPolicy()">Evaluate Tool Policy</button>
    <pre id="outPolicy">Click "Evaluate Tool Policy" to test RBAC &amp; parameter constraints...</pre>
  </div>
  <div class="card">
    <h2>3. Output Secret Leak Shield <span class="tag">redact_output_secrets</span></h2>
    <textarea id="outRaw" rows="3">Refund queued. Debug: key=PLACEHOLDER_KEY db=PLACEHOLDER_DSN auth=Bearer PLACEHOLDER_JWT</textarea>
    <button id="btnRedact" onclick="runRedact()">Redact Output Secrets</button>
    <pre id="outRedact">Click "Redact Output Secrets" to scan outbound payloads...</pre>
  </div>
  <div class="card">
    <h2>4. Full Guarded Execution <span class="tag">execute_guarded_tool</span></h2>
    <div class="row">
      <button id="btnExecBlocked" class="warn" onclick="runExec('delete_customer_record', 1200)">Test Blocked Delete</button>
      <button id="btnExecSafe" class="ok" onclick="runExec('issue_refund', 175)">Run Safe $175 Refund</button>
    </div>
    <pre id="outExec">Run a full end-to-end guarded tool call to append to the SHA-256 compliance chain...</pre>
  </div>
</div>
<div class="status-bar">
  <span id="chainBadge">SHA-256 Compliance Audit Chain: READY (0 entries)</span>
  <span style="color:var(--green);">ZERO EXTERNAL PAID APIS • DETERMINISTIC LOCAL LAB</span>
</div>
<script>
document.getElementById("outRaw").value = document.getElementById("outRaw").value
  .replace("PLACEHOLDER_KEY", "sk_" + "live_51N9xGuardRailDemoKey9988776655")
  .replace("PLACEHOLDER_DSN", "postgres://" + "svc_support:Pr0dPass#2026!@db-prod.internal:5432/billing")
  .replace("PLACEHOLDER_JWT", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9." + "eyJzdWIiOiJzdmNfYWdlbnQiLCJyb2xlIjoiYWRtaW4ifQ." + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c");
async function post(url, body) {
  const r = await fetch(url, { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body) });
  return r.json();
}
async function refreshAudit() {
  const r = await fetch("/api/audit");
  const d = await r.json();
  document.getElementById("chainBadge").textContent =
    "SHA-256 Compliance Audit Chain: VALID=" + d.chain.valid + " | Entries=" + d.chain.entries + " | Tip=" + String(d.chain.tip_hash).slice(0,16) + "...";
}
async function runScrub() {
  const res = await post("/api/scrub", { text: document.getElementById("inText").value, mode: "reversible" });
  document.getElementById("outScrub").textContent = JSON.stringify(res, null, 2);
}
async function runPolicy() {
  const res = await post("/api/policy", {
    role: document.getElementById("polRole").value,
    tool_name: document.getElementById("polTool").value,
    amount_usd: Number(document.getElementById("polAmt").value),
    approval_code: document.getElementById("polCode").value,
  });
  document.getElementById("outPolicy").textContent = JSON.stringify(res, null, 2);
}
async function runRedact() {
  const res = await post("/api/redact", { output_text: document.getElementById("outRaw").value });
  document.getElementById("outRedact").textContent = JSON.stringify(res, null, 2);
}
async function runExec(toolName, amt) {
  const res = await post("/api/execute", {
    role: "support_agent",
    tool_name: toolName,
    user_input: document.getElementById("inText").value,
    amount_usd: amt,
    approval_code: "",
    idempotency_key: "web-" + toolName + "-" + amt,
  });
  document.getElementById("outExec").textContent = JSON.stringify({
    status: res.status,
    guard_receipt: res.guard_receipt,
    policy_rule_id: res.policy_guard.policy_rule_id,
    pii_redactions: res.input_guard.redaction_count,
    secrets_blocked: res.output_guard ? res.output_guard.leaks_blocked : 0,
    final_output: res.final_output,
  }, null, 2);
  await refreshAudit();
}
refreshAudit();
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8054, log_level="warning")
