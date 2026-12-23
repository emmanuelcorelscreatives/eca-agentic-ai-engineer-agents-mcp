#!/usr/bin/env python3
"""MediVault Interactive 4K Healthcare Privacy Workbench (FastAPI, port 8046)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from medivault_agent import (
    enforce_clinician_signoff_gate,
    generate_deidentified_soap_note,
    scan_and_redact_phi,
    verify_zero_phi_egress_gate,
)

app = FastAPI(title="MediVault Privacy Workbench", version="1.0.0")
INTAKE_PATH = Path(__file__).parent / "patient_intake_raw.txt"


def _build_initial_state() -> dict[str, Any]:
    raw_text = INTAKE_PATH.read_text(encoding="utf-8")
    raw_gate = verify_zero_phi_egress_gate(raw_text)
    redaction = scan_and_redact_phi(raw_text, vault_session_id="MV-2026-046")
    cleared_gate = verify_zero_phi_egress_gate(redaction["redacted_text"])
    soap_res = generate_deidentified_soap_note(
        redaction["redacted_text"],
        cleared_gate["egress_clearance_token"],
    )
    signoff = enforce_clinician_signoff_gate(soap_res["soap_note"], clinician_approved=False)
    return {
        "raw_text": raw_text,
        "raw_gate": raw_gate,
        "redaction": redaction,
        "cleared_gate": cleared_gate,
        "soap": soap_res["soap_note"],
        "signoff": signoff,
    }


STATE = _build_initial_state()


class SignoffRequest(BaseModel):
    clinician_id: str = "MD-NPI-1098472615"
    rehydrate_locally: bool = True


@app.get("/api/snapshot")
def get_snapshot() -> JSONResponse:
    return JSONResponse(STATE)


@app.post("/api/signoff")
def post_signoff(req: SignoffRequest) -> JSONResponse:
    STATE["signoff"] = enforce_clinician_signoff_gate(
        STATE["soap"],
        clinician_approved=True,
        clinician_id=req.clinician_id,
        rehydrate_locally=req.rehydrate_locally,
        vault_session_id="MV-2026-046",
    )
    return JSONResponse(STATE["signoff"])


@app.post("/api/reset")
def post_reset() -> JSONResponse:
    global STATE
    STATE = _build_initial_state()
    return JSONResponse({"status": "reset", "signoff": STATE["signoff"]["status"]})


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>MediVault — Privacy-First Healthcare Intake &amp; Clinical SOAP Workbench</title>
<style>
  :root {
    --bg: #06131a;
    --panel: #0b1e28;
    --panel-alt: #0f2734;
    --border: #174152;
    --cyan: #22d3ee;
    --teal: #14b8a6;
    --emerald: #10b981;
    --rose: #f43f5e;
    --amber: #f59e0b;
    --text: #ecfeff;
    --muted: #94b8c7;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #0d2b38 0%, var(--bg) 60%);
    color: var(--text);
    font-family: "Inter", "Segoe UI", system-ui, sans-serif;
    padding: 36px 46px 64px;
    font-size: 20px;
    line-height: 1.5;
  }
  header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 24px;
    border-bottom: 2px solid var(--border);
    margin-bottom: 28px;
  }
  .brand h1 { font-size: 40px; font-weight: 800; letter-spacing: -0.5px; color: #fff; }
  .brand h1 span { color: var(--cyan); }
  .brand p { color: var(--muted); font-size: 20px; margin-top: 4px; }
  .pills { display: flex; gap: 14px; flex-wrap: wrap; }
  .pill {
    padding: 10px 20px;
    border-radius: 999px;
    font-weight: 700;
    font-size: 18px;
    border: 2px solid transparent;
  }
  .pill.cyan { background: rgba(34,211,238,0.14); border-color: var(--cyan); color: var(--cyan); }
  .pill.green { background: rgba(16,185,129,0.16); border-color: var(--emerald); color: #6ee7b7; }
  .pill.amber { background: rgba(245,158,11,0.16); border-color: var(--amber); color: #fcd34d; }
  .pill.rose { background: rgba(244,63,94,0.18); border-color: var(--rose); color: #fda4af; }

  .metrics {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 20px;
    margin-bottom: 28px;
  }
  .metric-card {
    background: var(--panel);
    border: 2px solid var(--border);
    border-radius: 18px;
    padding: 20px 24px;
  }
  .metric-label { font-size: 16px; text-transform: uppercase; letter-spacing: 1px; color: var(--muted); font-weight: 700; }
  .metric-val { font-size: 36px; font-weight: 800; margin-top: 6px; }
  .metric-sub { font-size: 16px; color: var(--muted); margin-top: 4px; }

  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; margin-bottom: 28px; }
  .card {
    background: var(--panel);
    border: 2px solid var(--border);
    border-radius: 20px;
    padding: 26px 28px;
  }
  .card-title {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 16px;
  }
  .card-title h2 { font-size: 25px; font-weight: 800; color: #fff; }
  pre.note-box {
    background: #040d12;
    border: 1.5px solid #163747;
    border-radius: 14px;
    padding: 20px;
    font-family: "Cascadia Code", "DejaVu Sans Mono", monospace;
    font-size: 17px;
    line-height: 1.55;
    white-space: pre-wrap;
    color: #d7f3f7;
    max-height: 480px;
    overflow-y: auto;
  }
  .tok { background: rgba(20,184,166,0.28); color: #5eead4; padding: 2px 7px; border-radius: 6px; font-weight: 700; }
  .leak { background: rgba(244,63,94,0.28); color: #fda4af; padding: 2px 7px; border-radius: 6px; font-weight: 700; }

  .allergy-banner {
    background: linear-gradient(90deg, rgba(244,63,94,0.26), rgba(244,63,94,0.10));
    border: 2px solid var(--rose);
    border-radius: 16px;
    padding: 18px 24px;
    margin-bottom: 22px;
    display: flex;
    align-items: center;
    gap: 16px;
    font-weight: 700;
    color: #fecdd3;
    font-size: 21px;
  }
  .vitals-row {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 14px;
    margin-bottom: 20px;
  }
  .vital {
    background: var(--panel-alt);
    border: 1.5px solid var(--border);
    border-radius: 12px;
    padding: 12px 16px;
  }
  .vital small { color: var(--muted); font-size: 14px; display: block; text-transform: uppercase; }
  .vital strong { font-size: 22px; color: var(--cyan); }
  .soap-sec { margin-bottom: 14px; }
  .soap-sec strong { color: var(--teal); font-size: 19px; display: block; margin-bottom: 4px; }
  .soap-sec ul { margin-left: 24px; }

  .signoff-box {
    background: linear-gradient(135deg, #0b222e, #091a24);
    border: 2px solid var(--amber);
    border-radius: 20px;
    padding: 26px 30px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 24px;
  }
  .signoff-box.approved { border-color: var(--emerald); }
  button.approve-btn {
    background: linear-gradient(135deg, var(--teal), var(--emerald));
    color: #031512;
    border: none;
    border-radius: 14px;
    padding: 18px 30px;
    font-size: 21px;
    font-weight: 800;
    cursor: pointer;
    box-shadow: 0 8px 24px rgba(16,185,129,0.32);
  }
  button.approve-btn:disabled { opacity: 0.6; cursor: default; }
  .footer { margin-top: 28px; text-align: right; color: var(--muted); font-size: 17px; }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1><span>MediVault</span> Healthcare Privacy Workbench</h1>
      <p>HIPAA Safe Harbor PHI Redaction · Zero-Leak Egress Gate · Clinician Sign-Off</p>
    </div>
    <div class="pills">
      <div class="pill cyan" id="pill-redacted">8 PHI Redacted</div>
      <div class="pill green" id="pill-egress">CLEARED_FOR_EGRESS · 0 LEAKS</div>
      <div class="pill amber" id="pill-signoff">PENDING_CLINICIAN_REVIEW</div>
    </div>
  </header>

  <section class="metrics">
    <div class="metric-card">
      <div class="metric-label">Raw Intake Egress Test</div>
      <div class="metric-val" style="color: var(--rose);" id="m-raw-leaks">BLOCKED (8 PHI)</div>
      <div class="metric-sub">Pre-redaction outbound leak prevented</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Vault Tokens Issued</div>
      <div class="metric-val" style="color: var(--cyan);" id="m-tokens">8 Local Tokens</div>
      <div class="metric-sub" id="m-audit">Audit SHA-256: —</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Outbound Egress Gate</div>
      <div class="metric-val" style="color: var(--emerald);" id="m-egress">0 PHI Leaks</div>
      <div class="metric-sub" id="m-token">Clearance: —</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Clinician Sign-Off Gate</div>
      <div class="metric-val" style="color: var(--amber);" id="m-hitl">HOLDING WRITE</div>
      <div class="metric-sub" id="m-receipt">Autonomous EHR write blocked</div>
    </div>
  </section>

  <section class="grid-2">
    <div class="card">
      <div class="card-title">
        <h2>1. Raw Patient Intake (Local Perimeter Only)</h2>
        <span class="pill rose">8 PHI IDENTIFIERS</span>
      </div>
      <pre class="note-box" id="raw-note"></pre>
    </div>
    <div class="card">
      <div class="card-title">
        <h2>2. Redacted Safe Harbor Payload (Outbound Safe)</h2>
        <span class="pill green">0 PHI · CLEARED</span>
      </div>
      <pre class="note-box" id="redacted-note"></pre>
    </div>
  </section>

  <section class="card" style="margin-bottom: 28px;">
    <div class="card-title">
      <h2>3. De-Identified Clinical SOAP Note (Tool 3 Output)</h2>
      <span class="pill cyan" id="soap-patient-pill">Patient Token: [NAME_01]</span>
    </div>
    <div class="allergy-banner" id="allergy-banner">CRITICAL ALLERGY ALERT: Loading...</div>
    <div class="vitals-row" id="vitals-row"></div>
    <div class="soap-sec"><strong>Subjective</strong><p id="soap-s"></p></div>
    <div class="soap-sec"><strong>Objective</strong><p id="soap-o"></p></div>
    <div class="soap-sec"><strong>Assessment</strong><p id="soap-a"></p></div>
    <div class="soap-sec"><strong>Plan</strong><ul id="soap-p"></ul></div>
  </section>

  <section class="signoff-box" id="signoff-box">
    <div>
      <h2 id="signoff-title" style="font-size: 26px; margin-bottom: 6px;">4. Clinician Sign-Off Gate — PENDING_CLINICIAN_REVIEW</h2>
      <p id="signoff-desc" style="color: var(--muted);">Autonomous EHR write and prescribing are strictly blocked until a licensed clinician verifies the SOAP note.</p>
    </div>
    <button class="approve-btn" id="approve-btn" onclick="approveSignoff()">Clinician Sign-Off &amp; Approve</button>
  </section>

  <div class="footer">Emmanuel Corels Academy · Agentic AI Engineer: The Complete AI Agents &amp; MCP Course</div>

<script>
function highlightRaw(text) {
  return text
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/(Elena Morales|04\/19\/1984|900-42-7819|MRN-482910|\(555\) 239-4810|elena\.morales\.test@example\.org|742 Cedarbrook Lane, Apt 4B, Austin, TX 78704|BCBS-TX-9948120)/g, '<span class="leak">$1</span>');
}
function highlightTokens(text) {
  return text
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/(\[[A-Z]+_\d{2}\])/g, '<span class="tok">$1</span>');
}
function renderSignoff(so) {
  const box = document.getElementById("signoff-box");
  const pill = document.getElementById("pill-signoff");
  const hitl = document.getElementById("m-hitl");
  const rec = document.getElementById("m-receipt");
  const title = document.getElementById("signoff-title");
  const desc = document.getElementById("signoff-desc");
  const btn = document.getElementById("approve-btn");
  if (so.status === "CLINICIAN_APPROVED") {
    box.classList.add("approved");
    pill.className = "pill green";
    pill.textContent = "CLINICIAN_APPROVED";
    hitl.style.color = "var(--emerald)";
    hitl.textContent = "APPROVED";
    rec.textContent = "Receipt SHA-256: " + so.signoff_receipt_sha256;
    title.textContent = "4. Clinician Sign-Off Gate — CLINICIAN_APPROVED (" + so.clinician_id + ")";
    const rh = so.rehydrated_patient_header;
    desc.textContent = "Signed SHA-256 receipt " + so.signoff_receipt_sha256 + " · Local EHR re-hydration: " + rh.patient_name + " (" + rh.mrn + ") [" + rh.boundary + "]";
    btn.textContent = "Approved & Logged";
    btn.disabled = true;
  }
}
async function load() {
  const res = await fetch("/api/snapshot");
  const data = await res.json();
  document.getElementById("m-raw-leaks").textContent = "BLOCKED (" + data.raw_gate.residual_phi_count + " PHI)";
  document.getElementById("m-tokens").textContent = data.redaction.phi_entities_redacted + " Local Tokens";
  document.getElementById("m-audit").textContent = "Audit SHA-256: " + data.redaction.redaction_audit_sha256;
  document.getElementById("m-token").textContent = "Clearance: " + data.cleared_gate.egress_clearance_token;
  document.getElementById("raw-note").innerHTML = highlightRaw(data.raw_text);
  document.getElementById("redacted-note").innerHTML = highlightTokens(data.redaction.redacted_text);
  document.getElementById("allergy-banner").textContent = "CRITICAL ALLERGY ALERT: " + data.soap.critical_allergy_alert;
  const v = data.soap.vitals;
  const rows = [
    ["Blood Pressure", v.blood_pressure],
    ["Heart Rate", v.heart_rate],
    ["Temperature", v.temperature],
    ["SpO2", v.spo2],
  ];
  document.getElementById("vitals-row").innerHTML = rows.map(function(pair) {
    return '<div class="vital"><small>' + pair[0] + '</small><strong>' + pair[1] + '</strong></div>';
  }).join("");
  document.getElementById("soap-s").textContent = data.soap.subjective;
  document.getElementById("soap-o").textContent = data.soap.objective;
  document.getElementById("soap-a").textContent = data.soap.assessment;
  document.getElementById("soap-p").innerHTML = data.soap.plan.map(function(p) {
    return '<li>' + p + '</li>';
  }).join("");
  renderSignoff(data.signoff);
}
async function approveSignoff() {
  const res = await fetch("/api/signoff", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ clinician_id: "MD-NPI-1098472615", rehydrate_locally: true }),
  });
  const so = await res.json();
  renderSignoff(so);
}
load();
</script>
</body>
</html>"""
    return HTMLResponse(html)
