#!/usr/bin/env python3
"""ClauseGuard Interactive Legal Compliance Web Workbench (FastAPI on port 8045)."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from clauseguard_agent import (
    DEFAULT_MSA,
    DEFAULT_PLAYBOOK,
    enforce_gate_core,
    evaluate_compliance_core,
    extract_clauses_core,
    generate_redlines_core,
)

app = FastAPI(title="ClauseGuard — Contract & Policy Compliance Workbench", version="1.0.0")

STATE = {"redlines_applied": False, "counsel_reviewer": ""}


class ApprovalRequest(BaseModel):
    redlines_applied: bool = True
    counsel_reviewer: str = "Elena Vance, Senior Commercial Counsel"


def _compute_snapshot() -> dict:
    extraction = extract_clauses_core(str(DEFAULT_MSA))
    evaluation = evaluate_compliance_core(extraction, str(DEFAULT_PLAYBOOK))
    redlines = generate_redlines_core(evaluation, str(DEFAULT_PLAYBOOK))
    gate = enforce_gate_core(
        evaluation,
        redlines_applied=STATE["redlines_applied"],
        counsel_reviewer=STATE["counsel_reviewer"] or None,
        playbook_path=str(DEFAULT_PLAYBOOK),
    )
    return {
        "extraction": extraction,
        "evaluation": evaluation,
        "redlines": redlines,
        "gate": gate,
        "redlines_applied": STATE["redlines_applied"],
    }


@app.get("/api/snapshot")
def get_snapshot() -> dict:
    return _compute_snapshot()


@app.post("/api/apply-redlines")
def apply_redlines(req: ApprovalRequest) -> dict:
    STATE["redlines_applied"] = req.redlines_applied
    STATE["counsel_reviewer"] = req.counsel_reviewer
    return _compute_snapshot()


@app.post("/api/reset")
def reset_state() -> dict:
    STATE["redlines_applied"] = False
    STATE["counsel_reviewer"] = ""
    return _compute_snapshot()


HTML_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8" />
<title>ClauseGuard — Contract & Policy Compliance Workbench</title>
<style>
  :root {
    --bg: #13090d; --panel: #1f0e15; --panel-alt: #28131c; --border: #4a2030;
    --text: #fbf4f6; --muted: #c9a7b3; --crimson: #e11d48; --amber: #f59e0b;
    --gold: #fbbf24; --green: #10b981; --blue: #38bdf8;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 28px 34px 48px;
    background: radial-gradient(circle at top right, #2e111d 0%, var(--bg) 62%);
    color: var(--text); font-family: "Inter", "Segoe UI", system-ui, sans-serif; line-height: 1.45;
  }
  .topbar { display: flex; justify-content: space-between; align-items: center; padding-bottom: 18px; border-bottom: 1px solid var(--border); margin-bottom: 22px; }
  .brand h1 { margin: 0; font-size: 32px; letter-spacing: -0.02em; color: #fff; }
  .brand p { margin: 4px 0 0; color: var(--muted); font-size: 16px; }
  .actions { display: flex; gap: 12px; align-items: center; }
  button { border: none; border-radius: 10px; padding: 13px 22px; font-size: 16px; font-weight: 700; cursor: pointer; }
  .btn-approve { background: linear-gradient(135deg, #f59e0b, #d97706); color: #160a0d; }
  .btn-reset { background: #361925; color: #f6dce4; border: 1px solid var(--border); }
  .gate-banner { border-radius: 14px; padding: 20px 24px; margin-bottom: 22px; display: flex; justify-content: space-between; align-items: center; border: 2px solid var(--crimson); background: rgba(225, 29, 72, 0.14); }
  .gate-banner.approved { border-color: var(--green); background: rgba(16, 185, 129, 0.14); }
  .gate-title { font-size: 24px; font-weight: 800; }
  .gate-sub { color: var(--muted); font-size: 15px; margin-top: 4px; }
  .meter-box { text-align: right; min-width: 260px; }
  .meter-score { font-size: 34px; font-weight: 900; color: var(--gold); }
  .meter-bar { height: 12px; background: #3a1a25; border-radius: 99px; overflow: hidden; margin-top: 6px; }
  .meter-fill { height: 100%; background: linear-gradient(90deg, #f59e0b, #e11d48); transition: width .35s ease; }
  .gate-banner.approved .meter-fill { background: var(--green); }
  .grid { display: grid; grid-template-columns: 1.05fr 1fr; gap: 22px; }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; }
  .card h2 { margin: 0 0 14px; font-size: 20px; color: var(--gold); }
  table { width: 100%; border-collapse: collapse; font-size: 15px; }
  th { text-align: left; color: var(--muted); font-size: 13px; text-transform: uppercase; padding: 8px 8px 10px; border-bottom: 1px solid var(--border); }
  td { padding: 10px 8px; border-bottom: 1px solid #301620; vertical-align: top; }
  .mono { font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; font-size: 14px; color: #f8d4e0; }
  .pill { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 800; }
  .CRITICAL { background: rgba(225, 29, 72, 0.25); color: #fda4af; border: 1px solid #e11d48; }
  .HIGH { background: rgba(245, 158, 11, 0.22); color: #fcd34d; border: 1px solid #f59e0b; }
  .MEDIUM { background: rgba(56, 189, 248, 0.18); color: #7dd3fc; border: 1px solid #38bdf8; }
  .LOW, .PASS { background: rgba(16, 185, 129, 0.2); color: #6ee7b7; border: 1px solid #10b981; }
  .MUST_FIX { background: #7f1d1d; color: #fecaca; }
  .FALLBACK { background: #451a03; color: #fde68a; }
  .redline-item { background: var(--panel-alt); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; margin-bottom: 14px; }
  .rl-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; font-weight: 700; }
  .diff-del { background: rgba(225, 29, 72, 0.14); border-left: 3px solid var(--crimson); padding: 8px 10px; border-radius: 6px; color: #fecdd3; font-size: 14px; text-decoration: line-through; margin-bottom: 8px; }
  .diff-add { background: rgba(16, 185, 129, 0.14); border-left: 3px solid var(--green); padding: 8px 10px; border-radius: 6px; color: #d1fae5; font-size: 14px; }
</style></head><body>
  <div class="topbar">
    <div class="brand">
      <h1>ClauseGuard — Contract &amp; Policy Compliance Workbench</h1>
      <p>Emmanuel Corels Academy · FastMCP Deterministic Playbook Engine · vendor_msa.md (MSA-2026-APEX-09)</p>
    </div>
    <div class="actions">
      <button id="btnApprove" class="btn-approve" onclick="applyRedlines()">Apply Approved Redlines &amp; Counsel Sign-Off</button>
      <button id="btnReset" class="btn-reset" onclick="resetReview()">Reset Raw MSA</button>
    </div>
  </div>
  <div id="gateBanner" class="gate-banner">
    <div>
      <div id="gateTitle" class="gate-title">Loading gate status...</div>
      <div id="gateSub" class="gate-sub"></div>
    </div>
    <div class="meter-box">
      <div id="riskScore" class="meter-score">-- / 100</div>
      <div class="meter-bar"><div id="riskFill" class="meter-fill" style="width:0%"></div></div>
    </div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Clause Evidence Table (SHA-256 Fingerprinted)</h2>
      <table><thead><tr><th>Clause</th><th>Section Title</th><th>Policy</th><th>SHA-256</th><th>Verdict</th></tr></thead>
      <tbody id="clauseBody"></tbody></table>
    </div>
    <div class="card">
      <h2>Side-by-Side Redline Diff &amp; Negotiation Posture</h2>
      <div id="redlineList"></div>
    </div>
  </div>
<script>
async function render() {
  const res = await fetch("/api/snapshot");
  const data = await res.json();
  const ev = data.evaluation;
  const gate = data.gate;
  const applied = data.redlines_applied;
  const banner = document.getElementById("gateBanner");
  banner.className = "gate-banner" + (gate.signature_allowed ? " approved" : "");
  document.getElementById("gateTitle").textContent = gate.gate_status;
  document.getElementById("gateSub").textContent = gate.signature_allowed
    ? "Counsel: " + gate.counsel_reviewer + " · Signed Review Packet: sha256:" + gate.packet_sha256 + " · Unresolved CRITICAL: 0"
    : "Playbook v" + ev.playbook_version + " · CRITICAL: " + ev.severity_counts.CRITICAL + " · HIGH: " + ev.severity_counts.HIGH + " · MEDIUM: " + ev.severity_counts.MEDIUM + " · Auto-signature strictly BLOCKED";
  const shownScore = applied ? gate.risk_score_after : ev.risk_score;
  document.getElementById("riskScore").textContent = shownScore + " / 100 " + (applied ? "LOW" : ev.overall_rating);
  document.getElementById("riskFill").style.width = Math.max(4, shownScore) + "%";
  const tbody = document.getElementById("clauseBody");
  tbody.innerHTML = ev.findings.map(function(f) {
    const sev = applied ? "LOW" : f.severity;
    const statusLabel = applied ? "REDLINED" : f.status;
    return "<tr><td class='mono'><strong>" + f.clause_id + "</strong></td><td>" + f.title + "</td><td class='mono'>" + f.policy_id + "</td><td class='mono'>" + f.sha256 + "</td><td><span class='pill " + sev + "'>" + statusLabel + " &middot; " + sev + "</span></td></tr>";
  }).join("");
  const rlist = document.getElementById("redlineList");
  rlist.innerHTML = data.redlines.redlines.map(function(r) {
    return "<div class='redline-item'><div class='rl-head'><span>" + r.clause_id + " &middot; " + r.title + " (" + r.policy_id + ")</span><span><span class='pill " + r.severity + "'>" + r.severity + "</span> <span class='pill " + r.posture + "'>" + r.posture + "</span></span></div><div class='diff-del'>- " + r.strike_through + "</div><div class='diff-add'>+ " + r.approved_replacement + "</div></div>";
  }).join("");
}
async function applyRedlines() {
  await fetch("/api/apply-redlines", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ redlines_applied: true, counsel_reviewer: "Elena Vance, Senior Commercial Counsel" }) });
  await render();
}
async function resetReview() { await fetch("/api/reset", { method: "POST" }); await render(); }
render();
</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML_PAGE
