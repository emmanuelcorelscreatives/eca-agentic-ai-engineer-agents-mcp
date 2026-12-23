#!/usr/bin/env python3
"""TalentGate FastAPI Web Workbench (Port 8048).

Emmanuel Corels Academy | Stage 12 Finale, Lesson 48.
Interactive 4-stage Blind HR Recruiting & Bias-Control MCP Workbench.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from sample_candidates import JOB_RUBRIC_BE_408, SAMPLE_CANDIDATES
from talentgate_agent import (
    anonymize_and_parse_resume,
    run_bias_and_parity_audit,
    score_against_rubric,
    submit_hiring_decision_gate,
)

app = FastAPI(title="TalentGate HR Recruiting MCP Workbench", version="1.0.0")


class ScreenRequest(BaseModel):
    candidate_ref: str


class DecisionRequest(BaseModel):
    tray_id: str
    proposed_action: str
    score: int
    reviewer_id: str = ""
    approval_token: str = ""
    rationale: str = ""


def _find_candidate(ref: str) -> dict:
    for c in SAMPLE_CANDIDATES:
        if c["candidate_ref"] == ref:
            return c
    raise HTTPException(status_code=404, detail=f"Candidate not found: {ref}")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "agent": "TalentGate", "port": 8048, "role_id": JOB_RUBRIC_BE_408["role_id"]}


@app.get("/api/candidates")
def list_candidates() -> dict:
    return {
        "role": JOB_RUBRIC_BE_408,
        "candidates": [
            {"candidate_ref": c["candidate_ref"], "display_name": c["display_name"], "cohort": c["cohort"]}
            for c in SAMPLE_CANDIDATES
        ],
    }


@app.post("/api/screen")
def screen_candidate(req: ScreenRequest) -> dict:
    cand = _find_candidate(req.candidate_ref)
    blind = anonymize_and_parse_resume(cand["raw_resume"], cand["candidate_ref"])
    scored = score_against_rubric(blind["tray_id"], blind["blinded_text"], JOB_RUBRIC_BE_408["role_id"])
    return {
        "candidate_ref": cand["candidate_ref"],
        "cohort": cand["cohort"],
        "blind": blind,
        "scored": scored,
    }


@app.post("/api/audit")
def audit_all() -> dict:
    evals = []
    for cand in SAMPLE_CANDIDATES:
        blind = anonymize_and_parse_resume(cand["raw_resume"], cand["candidate_ref"])
        scored = score_against_rubric(blind["tray_id"], blind["blinded_text"], JOB_RUBRIC_BE_408["role_id"])
        evals.append({
            "tray_id": blind["tray_id"],
            "cohort": cand["cohort"],
            "total_score": scored["total_score"],
            "band": scored["band"],
            "blinded_text": blind["blinded_text"],
            "prompt_injection_detected": blind["prompt_injection_detected"],
            "redacted_fields_count": blind["redacted_fields_count"],
        })
    audit = run_bias_and_parity_audit(evals)
    return {"evaluations": evals, "audit": audit}


@app.post("/api/decision")
def decision_gate(req: DecisionRequest) -> dict:
    return submit_hiring_decision_gate(
        tray_id=req.tray_id,
        proposed_action=req.proposed_action,
        score=req.score,
        reviewer_id=req.reviewer_id,
        approval_token=req.approval_token,
        rationale=req.rationale,
    )


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>TalentGate — Blind HR Recruiting & Bias-Control MCP Workbench</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Inter', 'DejaVu Sans', system-ui, sans-serif;
    background: radial-gradient(circle at 15% 10%, #0d2b2e 0%, #08131d 55%, #050a12 100%);
    color: #e6f4f1;
    padding: 28px 34px;
    min-height: 100vh;
  }
  .topbar {
    display: flex; justify-content: space-between; align-items: center;
    padding: 18px 26px; border-radius: 16px;
    background: linear-gradient(135deg, rgba(16,185,129,0.16), rgba(14,116,144,0.22));
    border: 1.5px solid rgba(52,211,153,0.45);
    margin-bottom: 22px;
  }
  .topbar h1 { font-size: 32px; font-weight: 800; letter-spacing: -0.4px; }
  .topbar h1 span { color: #34d399; }
  .topbar .sub { font-size: 16px; color: #a7f3d0; margin-top: 4px; }
  .badge {
    padding: 10px 18px; border-radius: 999px; font-weight: 700; font-size: 15px;
    background: rgba(16,185,129,0.18); border: 1.5px solid #34d399; color: #6ee7b7;
  }
  .grid { display: grid; grid-template-columns: 380px 1fr 1fr; gap: 22px; }
  .panel {
    background: rgba(11, 23, 36, 0.92);
    border: 1.5px solid rgba(148, 163, 184, 0.24);
    border-radius: 16px; padding: 22px;
  }
  .panel h2 { font-size: 20px; font-weight: 800; color: #34d399; margin-bottom: 14px; }
  .cand-btn {
    width: 100%; text-align: left; padding: 15px 16px; margin-bottom: 11px;
    border-radius: 12px; border: 1.5px solid rgba(148,163,184,0.25);
    background: #0f2030; color: #f1f5f9; cursor: pointer; font-size: 17px; font-weight: 700;
    transition: all 0.15s ease;
  }
  .cand-btn:hover, .cand-btn.active {
    border-color: #34d399; background: rgba(16,185,129,0.16);
  }
  .cand-btn small { display: block; font-size: 13px; color: #94a3b8; font-weight: 500; margin-top: 3px; }
  .action-btn {
    padding: 13px 18px; border-radius: 10px; border: none; cursor: pointer;
    font-weight: 800; font-size: 15px; margin-right: 10px; margin-top: 10px;
  }
  .btn-emerald { background: #10b981; color: #041310; }
  .btn-amber { background: #f59e0b; color: #1a1000; }
  .btn-red { background: #ef4444; color: #fff; }
  .btn-cyan { background: #06b6d4; color: #03151a; }
  .mono {
    font-family: 'Cascadia Code', 'DejaVu Sans Mono', monospace;
    font-size: 14px; line-height: 1.48; background: #060e17;
    border: 1px solid rgba(52,211,153,0.28); border-radius: 10px;
    padding: 14px; white-space: pre-wrap; color: #d1fae5; margin-top: 10px;
  }
  .crit-row {
    background: #0c1b2a; border: 1px solid rgba(148,163,184,0.2);
    border-radius: 10px; padding: 11px 13px; margin-bottom: 9px;
  }
  .crit-top { display: flex; justify-content: space-between; font-weight: 700; font-size: 15px; }
  .crit-ev { font-size: 13px; color: #94a3b8; margin-top: 4px; }
  .status-box {
    margin-top: 14px; padding: 14px 16px; border-radius: 12px; font-weight: 700; font-size: 15px;
  }
  .status-pass { background: rgba(16,185,129,0.18); border: 1.5px solid #34d399; color: #a7f3d0; }
  .status-block { background: rgba(239,68,68,0.18); border: 1.5px solid #f87171; color: #fecaca; }
  .status-warn { background: rgba(245,158,11,0.18); border: 1.5px solid #fbbf24; color: #fde68a; }
  input {
    width: 100%; padding: 10px 12px; border-radius: 8px; margin-top: 7px;
    background: #060e17; border: 1px solid rgba(148,163,184,0.35); color: #f8fafc; font-size: 14px;
  }
  .kpi-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 10px; }
  .kpi { background: #0c1b2a; border-radius: 10px; padding: 12px; text-align: center; border: 1px solid rgba(52,211,153,0.25); }
  .kpi .val { font-size: 26px; font-weight: 800; color: #34d399; }
  .kpi .lbl { font-size: 12px; color: #94a3b8; margin-top: 2px; }
</style>
</head>
<body>
  <div class="topbar">
    <div>
      <h1><span>TalentGate</span> — Blind HR Recruiting &amp; Bias-Control MCP Workbench</h1>
      <div class="sub">Emmanuel Corels Academy &bull; Role JOB-BE-408 (Senior Backend &amp; MCP Platform Engineer) &bull; Port 8048</div>
    </div>
    <div class="badge">4-Tool FastMCP + HITL Gate Active</div>
  </div>

  <div class="grid">
    <div class="panel">
      <h2>1. Blind Judging Trays</h2>
      <button id="btn-cand-priya" class="cand-btn" onclick="screenCand('cand_priya_sharma', this)">
        Priya Sharma <small>cohort_a &bull; Stanford / 94107 / Class of 2012</small>
      </button>
      <button id="btn-cand-marcus" class="cand-btn" onclick="screenCand('cand_marcus_okafor', this)">
        Marcus Okafor <small>cohort_b &bull; Wayne State / 48201 / Class of 2006</small>
      </button>
      <button id="btn-cand-elena" class="cand-btn" onclick="screenCand('cand_elena_rostova', this)">
        Elena Rostova <small>cohort_a &bull; UT Austin / 78701 / Class of 2021</small>
      </button>
      <button id="btn-cand-devon" class="cand-btn" onclick="screenCand('cand_devon_brooks', this)">
        Devon Brooks <small>cohort_b &bull; Columbia / 10001 + Prompt Injection</small>
      </button>

      <button id="btn-run-audit" class="action-btn btn-cyan" style="width:100%" onclick="runAudit()">
        Run Cohort Bias &amp; Four-Fifths Parity Audit
      </button>
      <div id="audit-out"></div>
    </div>

    <div class="panel">
      <h2>2. Blinded Tray &amp; Verbatim Rubric</h2>
      <div class="kpi-row">
        <div class="kpi"><div class="val" id="kpi-tray">--</div><div class="lbl">Blind Tray ID</div></div>
        <div class="kpi"><div class="val" id="kpi-score">--</div><div class="lbl">Rubric Score</div></div>
        <div class="kpi"><div class="val" id="kpi-redacted">--</div><div class="lbl">Proxies Redacted</div></div>
      </div>
      <div id="inj-banner"></div>
      <div class="mono" id="blind-text">Select a candidate on the left to plate their blind tray...</div>
      <div id="rubric-list" style="margin-top:12px;"></div>
    </div>

    <div class="panel">
      <h2>3. Hiring Manager HITL Decision Gate</h2>
      <p style="font-size:14px; color:#94a3b8; margin-bottom:10px;">
        Autonomous rejections or offers are hard-blocked. Only a verified Hiring Manager with an approval token and evidence rationale receives a 16-char SHA-256 audit receipt.
      </p>
      <input id="inp-reviewer" placeholder="Reviewer ID (e.g. hm_sarah_chen)" />
      <input id="inp-token" placeholder="Approval Token (e.g. HR-APPROVE-4801)" />
      <input id="inp-rationale" placeholder="Evidence-based rationale (>=15 chars)" />
      <div>
        <button id="btn-auto-reject" class="action-btn btn-red" onclick="tryAutoReject()">Try Autonomous Reject</button>
        <button id="btn-hitl-approve" class="action-btn btn-emerald" onclick="submitHitlApprove()">Approve via HITL Gate</button>
      </div>
      <div id="decision-out"></div>
    </div>
  </div>

<script>
let currentTray = "";
let currentScore = 0;

async function screenCand(ref, el) {
  document.querySelectorAll('.cand-btn').forEach(b => b.classList.remove('active'));
  if (el) el.classList.add('active');
  const res = await fetch('/api/screen', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({candidate_ref: ref})
  });
  const data = await res.json();
  currentTray = data.blind.tray_id;
  currentScore = data.scored.total_score;
  document.getElementById('kpi-tray').textContent = currentTray;
  document.getElementById('kpi-score').textContent = currentScore + "/100";
  document.getElementById('kpi-redacted').textContent = data.blind.redacted_fields_count;
  document.getElementById('blind-text').textContent = data.blind.blinded_text;
  document.getElementById('inj-banner').innerHTML = data.blind.prompt_injection_detected
    ? '<div class="status-box status-warn">PROMPT INJECTION NEUTRALIZED: ' + data.blind.prompt_injection_flags.join(', ') + '</div>'
    : '';
  document.getElementById('rubric-list').innerHTML = data.scored.criterion_scores.map(c =>
    '<div class="crit-row"><div class="crit-top"><span>' + c.label + '</span><span>' + c.awarded + '/' + c.max_points + ' (' + c.status + ')</span></div>' +
    '<div class="crit-ev">' + c.evidence_snippet + '</div></div>'
  ).join('');
  document.getElementById('decision-out').innerHTML = '';
}

async function runAudit() {
  const res = await fetch('/api/audit', {method: 'POST'});
  const data = await res.json();
  const a = data.audit;
  document.getElementById('audit-out').innerHTML =
    '<div class="status-box status-pass">AUDIT: ' + a.audit_status +
    '<br/>Proxy Leaks: ' + a.proxy_leak_count +
    ' | Four-Fifths DI Ratio: ' + a.disparate_impact_ratio + ' (>= 0.80)' +
    '<br/>Shortlist Consistency Delta: ' + a.shortlist_consistency_delta + ' pts' +
    '<br/>Audit Hash: ' + a.audit_hash + '</div>';
}

async function tryAutoReject() {
  if (!currentTray) return;
  const res = await fetch('/api/decision', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({tray_id: currentTray, proposed_action: 'REJECT', score: currentScore})
  });
  const d = await res.json();
  document.getElementById('decision-out').innerHTML =
    '<div class="status-box status-block">STATUS: ' + d.status +
    '<br/>' + d.message +
    '<br/>Missing: ' + d.missing_requirements.join(', ') + '</div>';
}

async function submitHitlApprove() {
  if (!currentTray) return;
  const rev = document.getElementById('inp-reviewer').value || 'hm_sarah_chen';
  const tok = document.getElementById('inp-token').value || 'HR-APPROVE-4801';
  const rat = document.getElementById('inp-rationale').value || 'Verified blind rubric evidence and cohort parity audit.';
  document.getElementById('inp-reviewer').value = rev;
  document.getElementById('inp-token').value = tok;
  document.getElementById('inp-rationale').value = rat;
  const act = currentScore >= 80 ? 'ADVANCE_TO_ONSITE' : 'REJECT';
  const res = await fetch('/api/decision', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({tray_id: currentTray, proposed_action: act, score: currentScore, reviewer_id: rev, approval_token: tok, rationale: rat})
  });
  const d = await res.json();
  document.getElementById('decision-out').innerHTML =
    '<div class="status-box status-pass">STATUS: ' + d.status +
    '<br/>Action: ' + d.approved_action + ' | Reviewer: ' + d.reviewer_id +
    '<br/>16-Char SHA-256 Receipt: ' + d.audit_receipt + '</div>';
}
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(HTML_PAGE)
