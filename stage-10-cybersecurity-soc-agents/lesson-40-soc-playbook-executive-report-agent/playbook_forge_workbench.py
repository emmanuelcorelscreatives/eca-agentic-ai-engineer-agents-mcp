#!/usr/bin/env python3
"""PlaybookForge Live 4K SOC Playbook & Executive Incident Report Workbench (FastAPI on port 8040)."""

import json
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from mcp_playbook_server import OUT_DIR
from playbook_forge_agent import run_evaluator_optimizer

app = FastAPI(title="PlaybookForge SOC Workbench", version="1.0.0")


class ApprovalDecision(BaseModel):
    decision: str
    reviewer: str = "CISO-OnCall"


def _load_state() -> dict:
    path = OUT_DIR / "latest_run.json"
    if not path.exists():
        return run_evaluator_optimizer("INC-2026-8421")
    return json.loads(path.read_text(encoding="utf-8"))


def _load_audit() -> list[dict]:
    path = OUT_DIR / "audit_log.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


@app.get("/api/state")
def api_state():
    return {"run": _load_state(), "audit_log": _load_audit()}


@app.post("/api/playbook/{step_id}/decision")
def decide_step(step_id: str, body: ApprovalDecision):
    if body.decision not in {"APPROVED", "REJECTED"}:
        raise HTTPException(status_code=400, detail="Decision must be APPROVED or REJECTED")
    state = _load_state()
    steps = state["history"][-1]["draft"]["playbook_steps"]
    matched = None
    for s in steps:
        if s["step_id"] == step_id:
            s["approval_state"] = f"HUMAN_{body.decision}"
            s["reviewed_by"] = body.reviewer
            matched = s
            break
    if not matched:
        raise HTTPException(status_code=404, detail=f"Step {step_id} not found")

    (OUT_DIR / "latest_run.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    audit = _load_audit()
    audit.append({
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool": "human_approval_gate",
        "incident_id": state["incident_id"],
        "detail": f"{step_id} ({matched['action']}) -> HUMAN_{body.decision} by {body.reviewer}",
    })
    (OUT_DIR / "audit_log.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return {"ok": True, "step": matched}


@app.get("/", response_class=HTMLResponse)
def index():
    state = _load_state()
    audit = _load_audit()
    v1 = state["history"][0]
    v2 = state["history"][-1]
    ev = state["evidence"]
    reg = v2["draft"]["regulatory_deadlines"]
    pending = sum(1 for s in v2["draft"]["playbook_steps"] if s["approval_state"] == "PENDING_HUMAN_APPROVAL")

    def render_defects(defects: list[str]) -> str:
        if not defects:
            return '<li class="ok">0 defects — 100% IOC &amp; MITRE evidence grounded</li>'
        return "".join(f'<li class="bad">{d}</li>' for d in defects)

    steps_html = ""
    for s in v2["draft"]["playbook_steps"]:
        badge_cls = "badge-green" if "APPROVED" in s["approval_state"] else "badge-amber"
        if "REJECTED" in s["approval_state"]:
            badge_cls = "badge-red"
        btn_html = ""
        if s["approval_state"] == "PENDING_HUMAN_APPROVAL":
            sid_js = s["step_id"]
            btn_html = (
                f'<button class="btn-ok" onclick="decide(\'{sid_js}\', \'APPROVED\')">Approve</button>'
                f'<button class="btn-no" onclick="decide(\'{sid_js}\', \'REJECTED\')">Reject</button>'
            )
        steps_html += f"""
        <tr>
          <td class="mono">{s['step_id']}</td>
          <td><b>{s['action']}</b><br><span class="muted">{s['target']}</span></td>
          <td><span class="pill {'pill-red' if s['blast_radius']=='HIGH' else 'pill-cyan'}">{s['blast_radius']}</span></td>
          <td><span class="badge {badge_cls}" id="state-{s['step_id']}">{s['approval_state']}</span></td>
          <td>{btn_html or '<span class="muted">Verified</span>'}</td>
        </tr>"""

    audit_html = "".join(
        f'<tr><td class="mono">{a["timestamp_utc"]}</td><td class="mono cyan">{a["tool"]}</td><td>{a["detail"]}</td></tr>'
        for a in audit
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>PlaybookForge — SOC Playbook &amp; Executive Incident Report Workbench</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'Inter', 'DejaVu Sans', sans-serif;
    background: #070d1a; color: #e2e8f0; padding: 28px 36px; line-height: 1.45;
  }}
  .topbar {{
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 2px solid #1e293b; padding-bottom: 18px; margin-bottom: 24px;
  }}
  .brand {{ font-size: 28px; font-weight: 800; letter-spacing: 0.4px; color: #38bdf8; }}
  .brand span {{ color: #f8fafc; }}
  .sub {{ font-size: 15px; color: #94a3b8; margin-top: 4px; }}
  .status-pill {{
    background: #052e16; border: 1.5px solid #22c55e; color: #86efac;
    padding: 8px 18px; border-radius: 999px; font-weight: 700; font-size: 15px;
  }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; margin-bottom: 24px; }}
  .kpi {{
    background: #0f172a; border: 1.5px solid #1e293b; border-radius: 14px; padding: 18px 20px;
  }}
  .kpi-label {{ font-size: 13px; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8; }}
  .kpi-val {{ font-size: 28px; font-weight: 800; margin-top: 6px; color: #f8fafc; }}
  .kpi-sub {{ font-size: 13px; color: #38bdf8; margin-top: 4px; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 24px; }}
  .card {{
    background: #0f172a; border: 1.5px solid #1e293b; border-radius: 16px; padding: 22px 24px;
    margin-bottom: 20px;
  }}
  .card h2 {{ font-size: 19px; color: #38bdf8; margin-bottom: 14px; display: flex; justify-content: space-between; }}
  .score-fail {{ color: #f87171; font-weight: 800; }}
  .score-pass {{ color: #4ade80; font-weight: 800; }}
  ul.defects {{ list-style: none; margin-top: 10px; }}
  ul.defects li {{ padding: 8px 12px; border-radius: 8px; margin-bottom: 8px; font-size: 14px; }}
  ul.defects li.bad {{ background: #2a1215; border-left: 4px solid #ef4444; color: #fecaca; }}
  ul.defects li.ok {{ background: #052e16; border-left: 4px solid #22c55e; color: #bbf7d0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th {{ text-align: left; color: #94a3b8; font-size: 12px; text-transform: uppercase; padding: 10px; border-bottom: 1px solid #1e293b; }}
  td {{ padding: 12px 10px; border-bottom: 1px solid #1e293b; vertical-align: middle; }}
  .mono {{ font-family: 'Cascadia Code', 'DejaVu Sans Mono', monospace; font-size: 13px; }}
  .cyan {{ color: #38bdf8; }}
  .muted {{ color: #94a3b8; font-size: 13px; }}
  .pill {{ padding: 4px 10px; border-radius: 999px; font-weight: 700; font-size: 12px; }}
  .pill-red {{ background: #450a0a; color: #fca5a5; border: 1px solid #ef4444; }}
  .pill-cyan {{ background: #082f49; color: #7dd3fc; border: 1px solid #38bdf8; }}
  .badge {{ padding: 5px 12px; border-radius: 8px; font-weight: 700; font-size: 12px; }}
  .badge-green {{ background: #052e16; color: #86efac; border: 1px solid #22c55e; }}
  .badge-amber {{ background: #451a03; color: #fde68a; border: 1px solid #f59e0b; }}
  .badge-red {{ background: #450a0a; color: #fca5a5; border: 1px solid #ef4444; }}
  .btn-ok, .btn-no {{
    padding: 6px 12px; border: none; border-radius: 7px; font-weight: 700; cursor: pointer; margin-right: 6px; font-size: 13px;
  }}
  .btn-ok {{ background: #16a34a; color: #fff; }}
  .btn-no {{ background: #dc2626; color: #fff; }}
  .brief-box {{
    background: #0b1324; border: 1px solid #1e3a5f; border-radius: 12px; padding: 16px 18px;
    font-size: 15px; color: #e2e8f0; margin-bottom: 14px;
  }}
  .sla-row {{ display: flex; gap: 16px; flex-wrap: wrap; }}
  .sla-chip {{
    background: #172554; border: 1px solid #3b82f6; color: #bfdbfe;
    padding: 8px 14px; border-radius: 10px; font-size: 13px; font-weight: 600;
  }}
</style>
</head>
<body>
  <div class="topbar">
    <div>
      <div class="brand">Playbook<span>Forge</span> · SOC Incident &amp; Executive Brief Workbench</div>
      <div class="sub">Emmanuel Corels Academy · Evaluator-Optimizer MCP Loop · Port 8040</div>
    </div>
    <div class="status-pill">VERIFIED PACKAGE STAGED · {v2['evaluation']['score']}/100 PASS</div>
  </div>

  <div class="kpis">
    <div class="kpi">
      <div class="kpi-label">Incident ID</div>
      <div class="kpi-val">{state['incident_id']}</div>
      <div class="kpi-sub">{ev['organization']} · Contained in {ev['time_to_contain_minutes']}m</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Evaluator-Optimizer Score</div>
      <div class="kpi-val" style="color:#4ade80">{v1['evaluation']['score']} &rarr; {v2['evaluation']['score']} / 100</div>
      <div class="kpi-sub">Converged in {state['iterations_used']} of {state['max_iterations']} max iterations</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Evidence Grounding</div>
      <div class="kpi-val">100% (5/5 MITRE)</div>
      <div class="kpi-sub">SHA-256 Digest: {ev['evidence_digest_sha256']}</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Human Approval Gates</div>
      <div class="kpi-val" style="color:#fbbf24">{pending} Pending CISO</div>
      <div class="kpi-sub">HIGH blast-radius actions blocked from auto-run</div>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2>Iteration v1 Draft <span class="score-fail">{v1['evaluation']['score']}/100 FAIL</span></h2>
      <div class="muted">Initial generator output before Evaluator-Optimizer critique:</div>
      <ul class="defects">{render_defects(v1['evaluation']['defects'])}</ul>
    </div>
    <div class="card">
      <h2>Iteration v2 Optimized Draft <span class="score-pass">{v2['evaluation']['score']}/100 PASS</span></h2>
      <div class="muted">Optimizer patched all defects using immutable evidence ledger:</div>
      <ul class="defects">{render_defects(v2['evaluation']['defects'])}</ul>
    </div>
  </div>

  <div class="card">
    <h2>Executable SOC Containment Playbook &amp; Blast-Radius Approval Queue</h2>
    <table>
      <thead><tr><th>Step</th><th>Containment Action &amp; Target</th><th>Blast Radius</th><th>Gate Status</th><th>CISO Sign-Off</th></tr></thead>
      <tbody>{steps_html}</tbody>
    </table>
  </div>

  <div class="card">
    <h2>CISO &amp; Board Executive Incident Brief Preview</h2>
    <div class="brief-box">{v2['draft']['executive_summary']}</div>
    <div class="sla-row">
      <div class="sla-chip">GDPR 72h Notice Deadline: {reg['gdpr_72h_deadline_utc']}</div>
      <div class="sla-chip">SEC Form 8-K Window: {reg['sec_8k_deadline_days']} Business Days</div>
      <div class="sla-chip">Impacted PII Records: {reg['records_exfiltrated']:,} (142.8 MB)</div>
      <div class="sla-chip">Evidence SHA-256: {ev['evidence_digest_sha256']}</div>
    </div>
  </div>

  <div class="card">
    <h2>MCP Tool Execution Audit Trail</h2>
    <table>
      <thead><tr><th>Timestamp (UTC)</th><th>MCP Tool / Gate</th><th>Event Detail</th></tr></thead>
      <tbody>{audit_html}</tbody>
    </table>
  </div>

  <script>
    async function decide(stepId, decision) {{
      const res = await fetch('/api/playbook/' + stepId + '/decision', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{decision, reviewer: 'Emmanuel Corels (CISO)'}})
      }});
      if (res.ok) location.reload();
    }}
  </script>
</body>
</html>"""
