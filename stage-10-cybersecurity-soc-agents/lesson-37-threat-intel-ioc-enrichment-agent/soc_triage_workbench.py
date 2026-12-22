#!/usr/bin/env python3
"""ThreatPulse SOC Threat Triage Workbench (FastAPI on port 8037)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "soc_env" / "reports"
ALERTS_DIR = BASE_DIR / "soc_env" / "alerts"

app = FastAPI(title="ThreatPulse SOC Threat Triage Workbench")


def _load_report(batch_id: str = "BATCH-407") -> dict:
    p = REPORTS_DIR / f"triage_{batch_id}_report.json"
    if not p.exists():
        return {"batch_id": batch_id, "status": "pending", "metrics": {}, "enriched_indicators": [], "campaigns": [], "response_actions": []}
    return json.loads(p.read_text(encoding="utf-8"))


def _load_audit() -> list[dict]:
    p = REPORTS_DIR / "audit_trail.jsonl"
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


@app.get("/api/report")
def api_report() -> JSONResponse:
    return JSONResponse(_load_report())


@app.get("/api/audit")
def api_audit() -> JSONResponse:
    return JSONResponse({"entries": _load_audit()})


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    rep = _load_report()
    audit = _load_audit()
    m = rep.get("metrics", {})

    ioc_rows = []
    for item in rep.get("enriched_indicators", []):
        if item["verdict"] == "SUPPRESS_FALSE_POSITIVE":
            badge = '<span class="badge badge-green">SUPPRESSED CDN</span>'
            score_cls = "score-low"
        else:
            badge = '<span class="badge badge-red">CRITICAL C2</span>'
            score_cls = "score-crit"
        mitre = ", ".join(item.get("mitre_attack") or []) or "None"
        camp = item.get("campaign_id") or "Allowlisted CDN"
        ioc_rows.append(
            f"<tr><td class=\"mono\">{item['indicator']}</td>"
            f"<td>{item['ioc_type'].upper()}</td>"
            f"<td class=\"mono {score_cls}\">{item['risk_score']}/100</td>"
            f"<td class=\"mono\">{item.get('vt_detections', '0/72')}</td>"
            f"<td>{badge}</td>"
            f"<td class=\"mono\">{camp}</td>"
            f"<td class=\"mono\">{mitre}</td></tr>"
        )

    action_rows = []
    for act in rep.get("response_actions", []):
        if act["status"] == "PENDING_HUMAN_APPROVAL":
            st_badge = '<span class="badge badge-amber">PENDING HUMAN APPROVAL</span>'
        else:
            st_badge = '<span class="badge badge-emerald">AUTO EXECUTED</span>'
        action_rows.append(
            f"<tr><td class=\"mono\">{act['indicator']}</td>"
            f"<td class=\"mono\">{act['action']}</td>"
            f"<td>{st_badge}</td>"
            f"<td>{act['reason']}</td></tr>"
        )

    camp_cards = []
    for c in rep.get("campaigns", []):
        inds = " · ".join(c["indicators"])
        fams = ", ".join(c["malware_families"])
        techs = " ".join(f'<span class="pill-tech">{t}</span>' for t in c["mitre_attack"])
        camp_cards.append(
            f'<div class="camp-card"><div class="camp-head"><span class="mono camp-id">{c["campaign_id"]}</span>'
            f'<span class="badge badge-red">MAX RISK {c["max_risk_score"]}/100</span></div>'
            f'<div class="camp-meta">Malware Families: <strong>{fams}</strong></div>'
            f'<div class="camp-meta mono">Linked IOCs: {inds}</div>'
            f'<div class="camp-techs">{techs}</div></div>'
        )

    audit_rows = []
    for e in audit:
        audit_rows.append(
            f"<tr><td class=\"mono muted\">{e['timestamp']}</td>"
            f"<td class=\"mono cyan\">{e['tool']}</td>"
            f"<td>{e['summary']}</td></tr>"
        )

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>ThreatPulse SOC Threat Triage Workbench</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: #071217; color: #e2f1f4; font-family: "Inter", "DejaVu Sans", sans-serif; padding: 34px 42px; }}
  .topbar {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #12323d; padding-bottom: 18px; margin-bottom: 26px; }}
  .brand {{ font-size: 32px; font-weight: 800; letter-spacing: 0.4px; color: #f8fafc; }}
  .brand span {{ color: #10b981; }}
  .sub {{ font-size: 16px; color: #7dd3fc; margin-top: 4px; }}
  .host-pill {{ background: #0f2933; border: 1px solid #10b981; color: #6ee7b7; padding: 10px 18px; border-radius: 999px; font-weight: 700; font-size: 16px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; margin-bottom: 26px; }}
  .kpi {{ background: #0c1e26; border: 1px solid #173a47; border-radius: 14px; padding: 20px 22px; }}
  .kpi-val {{ font-size: 40px; font-weight: 800; margin-bottom: 6px; }}
  .kpi-lbl {{ font-size: 15px; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.6px; }}
  .c-cyan {{ color: #38bdf8; }} .c-red {{ color: #f87171; }} .c-green {{ color: #34d399; }} .c-amber {{ color: #fbbf24; }}
  .panel {{ background: #0c1e26; border: 1px solid #173a47; border-radius: 14px; padding: 22px 24px; margin-bottom: 22px; }}
  .panel h2 {{ font-size: 21px; font-weight: 700; color: #f1f5f9; margin-bottom: 14px; display: flex; align-items: center; gap: 10px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 16px; }}
  th {{ text-align: left; color: #7dd3fc; font-size: 13px; text-transform: uppercase; letter-spacing: 0.7px; padding: 10px 12px; border-bottom: 1px solid #1a4150; }}
  td {{ padding: 12px 12px; border-bottom: 1px solid #122c37; vertical-align: middle; }}
  .mono {{ font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; }}
  .muted {{ color: #94a3b8; }} .cyan {{ color: #38bdf8; }}
  .score-low {{ color: #34d399; font-weight: 700; }} .score-crit {{ color: #f87171; font-weight: 700; }}
  .badge {{ display: inline-block; padding: 5px 12px; border-radius: 999px; font-size: 13px; font-weight: 800; letter-spacing: 0.4px; }}
  .badge-red {{ background: rgba(239,68,68,0.18); color: #fca5a5; border: 1px solid #ef4444; }}
  .badge-green {{ background: rgba(16,185,129,0.18); color: #6ee7b7; border: 1px solid #10b981; }}
  .badge-emerald {{ background: rgba(16,185,129,0.18); color: #6ee7b7; border: 1px solid #10b981; }}
  .badge-amber {{ background: rgba(245,158,11,0.20); color: #fde68a; border: 1px solid #f59e0b; }}
  .camp-card {{ background: #09171e; border: 1px solid #ef4444; border-radius: 12px; padding: 18px 20px; }}
  .camp-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }}
  .camp-id {{ font-size: 20px; font-weight: 800; color: #fca5a5; }}
  .camp-meta {{ font-size: 15px; color: #cbd5e1; margin-bottom: 8px; }}
  .camp-techs {{ display: flex; gap: 10px; flex-wrap: wrap; margin-top: 8px; }}
  .pill-tech {{ background: #132f3c; border: 1px solid #38bdf8; color: #bae6fd; padding: 4px 12px; border-radius: 8px; font-family: monospace; font-weight: 700; font-size: 14px; }}
</style></head><body>
  <div class="topbar">
    <div><div class="brand">Threat<span>Pulse</span> SOC Workbench</div>
    <div class="sub">Emmanuel Corels Academy · Multi-Feed MCP IOC Enrichment &amp; Campaign Triage · Batch {rep.get("batch_id", "BATCH-407")}</div></div>
    <div class="host-pill">HOST: {rep.get("affected_host", "FIN-WS-019")} · MCP STDIO CONNECTED</div>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="kpi-val c-cyan">{m.get("total_iocs", 0)}</div><div class="kpi-lbl">IOCs Triaged</div></div>
    <div class="kpi"><div class="kpi-val c-red">{m.get("critical_escalated", 0)}</div><div class="kpi-lbl">Critical Escalated</div></div>
    <div class="kpi"><div class="kpi-val c-green">{m.get("false_positives_suppressed", 0)}</div><div class="kpi-lbl">False Positives Suppressed</div></div>
    <div class="kpi"><div class="kpi-val c-amber">{m.get("firewall_blocks_pending_approval", 0)}</div><div class="kpi-lbl">Firewall Blocks Awaiting Human Sign-Off</div></div>
  </div>
  <div class="panel"><h2>Multi-Feed Enriched IOC Verdicts</h2>
    <table><thead><tr><th>Indicator</th><th>Type</th><th>Risk</th><th>VT Hits</th><th>Verdict</th><th>Campaign</th><th>MITRE ATT&amp;CK</th></tr></thead>
    <tbody>{"".join(ioc_rows)}</tbody></table></div>
  <div class="panel"><h2>Correlated Threat Campaign</h2>{"".join(camp_cards)}</div>
  <div class="panel"><h2>Policy-Gated SOC Response &amp; Human-in-the-Loop Firewall Queue</h2>
    <table><thead><tr><th>Indicator</th><th>Action</th><th>Gate Status</th><th>Policy Rationale</th></tr></thead>
    <tbody>{"".join(action_rows)}</tbody></table></div>
  <div class="panel"><h2>MCP Tool Audit Trail</h2>
    <table><thead><tr><th>UTC Timestamp</th><th>MCP Tool</th><th>Summary</th></tr></thead>
    <tbody>{"".join(audit_rows)}</tbody></table></div>
</body></html>"""
    return HTMLResponse(html)
