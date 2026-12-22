"""LogChronicle Live FastAPI SIEM & Firewall Incident Timeline Workbench (Port 8039)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

LAB_DIR = Path(__file__).parent
DATA_DIR = LAB_DIR / "data"
REPORT_FILE = DATA_DIR / "incident_report.json"
AUDIT_FILE = DATA_DIR / "audit_log.json"

app = FastAPI(title="LogChronicle SIEM & Firewall Incident Workbench", version="1.0.0")


def _load_report() -> dict:
    if not REPORT_FILE.exists():
        raise HTTPException(status_code=404, detail="Run log_chronicle_agent.py first to generate incident_report.json")
    return json.loads(REPORT_FILE.read_text())


def _load_audit() -> list[dict]:
    if not AUDIT_FILE.exists():
        return []
    return json.loads(AUDIT_FILE.read_text())


@app.get("/api/report")
def get_report() -> dict:
    return _load_report()


@app.get("/api/audit")
def get_audit() -> list[dict]:
    return _load_audit()


@app.post("/api/approvals/{action_id}")
def approve_action(action_id: str, decision: str = "APPROVE") -> dict:
    report = _load_report()
    actions = report["containment"]["actions"]
    target = next((a for a in actions if a["action_id"] == action_id), None)
    if not target:
        raise HTTPException(status_code=404, detail=f"Action {action_id} not found")
    new_status = "APPROVED_BY_ANALYST" if decision.upper() == "APPROVE" else "REJECTED_BY_ANALYST"
    target["status"] = new_status
    report["containment"]["pending_approval_count"] = sum(
        1 for a in actions if a["status"] == "PENDING_HUMAN_APPROVAL"
    )
    REPORT_FILE.write_text(json.dumps(report, indent=2))

    entries = _load_audit()
    entries.append({
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool": "human_approval_gate",
        "status": new_status,
        "detail": f"{action_id}: {target['title']}",
    })
    AUDIT_FILE.write_text(json.dumps(entries, indent=2))
    return {"action_id": action_id, "status": new_status}


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    report = _load_report()
    audit = _load_audit()
    tl = report["timeline_analysis"]
    ct = report["containment"]

    timeline_rows = ""
    for hop in tl["timeline"]:
        timeline_rows += f"""
        <div class="hop-card">
          <div class="hop-badge">HOP {hop['hop']} &middot; {hop['timestamp'][11:19]} UTC</div>
          <div class="hop-tactic">{hop['mitre_tactic']} <span class="muted">({hop['mitre_technique']})</span></div>
          <div class="hop-route">{hop['src_ip']} &rarr; {hop['dst_ip']}:{hop['dst_port']} &nbsp;|&nbsp; <span class="tag">{hop['event_id']}</span></div>
          <div class="hop-desc">{hop['summary']}</div>
        </div>
        """

    flow_rows = ""
    for fl in tl["correlated_flows"]:
        is_bad = "C2" in fl["c2_reputation"] or "TUNNEL" in fl["c2_reputation"]
        cls = "pill-red" if is_bad else "pill-amber"
        flow_rows += f"""
        <tr>
          <td><strong>{fl['flow_id']}</strong></td>
          <td>{fl['timestamp'][11:19]} UTC</td>
          <td>{fl['direction']}</td>
          <td>{fl['src_ip']} &rarr; {fl['dst_ip']}:{fl['dst_port']} ({fl['proto']})</td>
          <td>{fl['dst_domain']}</td>
          <td><strong>{fl['bytes_out_mb']} MB</strong></td>
          <td><span class="pill {cls}">{fl['c2_reputation']}</span></td>
        </tr>
        """

    action_cards = ""
    for act in ct["actions"]:
        is_auto = act["status"] == "AUTO_EXECUTED"
        badge_cls = "pill-green" if is_auto else ("pill-amber" if act["status"] == "PENDING_HUMAN_APPROVAL" else "pill-cyan")
        btn_html = ""
        if act["status"] == "PENDING_HUMAN_APPROVAL":
            btn_html = f"""
            <div class="btn-row">
              <button class="btn-approve" onclick="decide('{act['action_id']}','APPROVE')">Approve Execution</button>
              <button class="btn-reject" onclick="decide('{act['action_id']}','REJECT')">Hold / Reject</button>
            </div>
            """
        action_cards += f"""
        <div class="action-card">
          <div class="action-top">
            <span class="action-id">{act['action_id']}</span>
            <span class="pill {badge_cls}" id="status-{act['action_id']}">{act['status']}</span>
          </div>
          <div class="action-title">{act['title']}</div>
          <div class="action-meta">Blast Radius: <strong>{act['blast_radius']}</strong> &middot; {act['reason']}</div>
          {btn_html}
        </div>
        """

    audit_rows = ""
    for row in audit[-8:]:
        audit_rows += f"""
        <tr>
          <td>{row['timestamp'][11:19]} UTC</td>
          <td><code>{row['tool']}</code></td>
          <td><span class="pill pill-cyan">{row['status']}</span></td>
          <td>{row['detail']}</td>
        </tr>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>LogChronicle — SIEM &amp; Firewall Incident Workbench</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #070d19; color: #e2e8f0; padding: 34px 44px; }}
    .header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #1e293b; padding-bottom: 20px; margin-bottom: 26px; }}
    .brand {{ font-size: 36px; font-weight: 800; color: #38bdf8; letter-spacing: 0.4px; }}
    .sub {{ font-size: 18px; color: #94a3b8; margin-top: 4px; }}
    .verdict-pill {{ background: rgba(239,68,68,0.18); border: 2px solid #ef4444; color: #fca5a5; padding: 10px 22px; border-radius: 999px; font-size: 19px; font-weight: 800; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin-bottom: 28px; }}
    .kpi {{ background: #0f172a; border: 1px solid #1e293b; border-radius: 16px; padding: 22px; }}
    .kpi-label {{ font-size: 15px; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8; }}
    .kpi-val {{ font-size: 40px; font-weight: 800; margin-top: 8px; }}
    .red {{ color: #f87171; }} .cyan {{ color: #38bdf8; }} .amber {{ color: #fbbf24; }} .green {{ color: #34d399; }}
    .section {{ background: #0f172a; border: 1px solid #1e293b; border-radius: 16px; padding: 24px 28px; margin-bottom: 26px; }}
    .section h2 {{ font-size: 24px; color: #f8fafc; margin-bottom: 16px; border-left: 5px solid #38bdf8; padding-left: 14px; }}
    .timeline-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 18px; }}
    .hop-card {{ background: #0b1222; border: 1px solid #263449; border-radius: 12px; padding: 18px; }}
    .hop-badge {{ font-size: 14px; font-weight: 800; color: #38bdf8; letter-spacing: 0.8px; }}
    .hop-tactic {{ font-size: 20px; font-weight: 700; color: #f8fafc; margin: 6px 0; }}
    .hop-route {{ font-family: monospace; font-size: 16px; color: #fbbf24; margin-bottom: 6px; }}
    .hop-desc {{ font-size: 15px; color: #cbd5e1; line-height: 1.45; }}
    .muted {{ color: #94a3b8; font-weight: 500; font-size: 15px; }}
    .tag {{ background: #1e293b; color: #e2e8f0; padding: 2px 8px; border-radius: 6px; font-size: 14px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 16px; }}
    th, td {{ text-align: left; padding: 13px 14px; border-bottom: 1px solid #1e293b; }}
    th {{ color: #94a3b8; font-size: 14px; text-transform: uppercase; letter-spacing: 0.8px; }}
    .pill {{ display: inline-block; padding: 5px 12px; border-radius: 999px; font-size: 13px; font-weight: 800; }}
    .pill-red {{ background: rgba(239,68,68,0.2); color: #fca5a5; border: 1px solid #ef4444; }}
    .pill-amber {{ background: rgba(245,158,11,0.2); color: #fcd34d; border: 1px solid #f59e0b; }}
    .pill-green {{ background: rgba(16,185,129,0.2); color: #6ee7b7; border: 1px solid #10b981; }}
    .pill-cyan {{ background: rgba(56,189,248,0.18); color: #7dd3fc; border: 1px solid #38bdf8; }}
    .actions-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 18px; }}
    .action-card {{ background: #0b1222; border: 1px solid #263449; border-radius: 12px; padding: 18px; }}
    .action-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }}
    .action-id {{ font-family: monospace; font-size: 16px; font-weight: 800; color: #94a3b8; }}
    .action-title {{ font-size: 19px; font-weight: 700; color: #f8fafc; margin-bottom: 8px; }}
    .action-meta {{ font-size: 15px; color: #cbd5e1; line-height: 1.45; }}
    .btn-row {{ display: flex; gap: 12px; margin-top: 14px; }}
    button {{ cursor: pointer; border: none; border-radius: 8px; padding: 9px 16px; font-size: 14px; font-weight: 700; }}
    .btn-approve {{ background: #10b981; color: #052e16; }}
    .btn-reject {{ background: #334155; color: #e2e8f0; }}
    code {{ font-family: monospace; color: #7dd3fc; font-size: 15px; }}
  </style>
</head>
<body>
  <div class="header">
    <div>
      <div class="brand">LogChronicle &middot; SIEM &amp; Firewall Incident Workbench</div>
      <div class="sub">Incident {tl['incident_id']} &middot; Principal: {tl['seed_principal']} &middot; Compromised Host: {tl['compromised_host']} ({tl['compromised_host_ip']}) &middot; Emmanuel Corels Academy</div>
    </div>
    <div class="verdict-pill">{tl['verdict']} &middot; {tl['risk_score']}/100</div>
  </div>

  <div class="kpi-grid">
    <div class="kpi">
      <div class="kpi-label">Composite Risk Score</div>
      <div class="kpi-val red">{tl['risk_score']}/100</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Correlated Attack Hops</div>
      <div class="kpi-val cyan">{tl['correlated_hops']} Stages ({tl['dwell_time']})</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Confirmed C2 Exfiltration</div>
      <div class="kpi-val amber">{tl['exfiltrated_https_mb']} MB</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Containment Policy Gate</div>
      <div class="kpi-val green">{ct['auto_executed_count']} Auto / {ct['pending_approval_count']} Pending</div>
    </div>
  </div>

  <div class="section" id="timeline-section">
    <h2>Correlated MITRE ATT&amp;CK Incident Timeline (14,280 Raw Events &rarr; 4-Hop Chain)</h2>
    <div class="timeline-grid">{timeline_rows}</div>
  </div>

  <div class="section" id="flows-section">
    <h2>Correlated Firewall East-West &amp; Egress Flows (fw-internal-01 + fw-edge-01)</h2>
    <table>
      <thead><tr><th>Flow ID</th><th>UTC Time</th><th>Direction</th><th>Route</th><th>Destination Domain</th><th>Bytes Out</th><th>Reputation</th></tr></thead>
      <tbody>{flow_rows}</tbody>
    </table>
  </div>

  <div class="section" id="containment-section">
    <h2>Human-in-the-Loop Containment Approval Queue</h2>
    <div class="actions-grid">{action_cards}</div>
  </div>

  <div class="section" id="audit-section">
    <h2>Live MCP Tool Execution &amp; Approval Audit Trail</h2>
    <table>
      <thead><tr><th>UTC Time</th><th>MCP Tool / Gate</th><th>Status</th><th>Detail</th></tr></thead>
      <tbody>{audit_rows}</tbody>
    </table>
  </div>

  <script>
    async function decide(actionId, decision) {{
      const resp = await fetch('/api/approvals/' + actionId + '?decision=' + decision, {{ method: 'POST' }});
      if (resp.ok) location.reload();
    }}
  <\/script>
</body>
</html>"""
