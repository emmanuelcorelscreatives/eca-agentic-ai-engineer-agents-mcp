#!/usr/bin/env python3
"""PhishLens — Live FastAPI SOC Phishing Investigation Workbench (port 8038).
Stage 10, Lesson 38 | Emmanuel Corels Academy.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

from mcp_phishing_server import AUDIT_FILE, REPORT_JSON

app = FastAPI(title="PhishLens SOC Phishing Investigation Workbench")


def _load_report() -> dict[str, Any]:
    if not REPORT_JSON.exists():
        return {"batch_id": "MAIL-BATCH-308", "summary": {}, "investigations": [], "pending_approvals": []}
    return json.loads(REPORT_JSON.read_text(encoding="utf-8"))


def _load_audit() -> list[dict[str, Any]]:
    if not AUDIT_FILE.exists():
        return []
    lines = [ln.strip() for ln in AUDIT_FILE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [json.loads(ln) for ln in lines]


@app.get("/api/report")
def api_report() -> JSONResponse:
    return JSONResponse(_load_report())


@app.get("/api/audit")
def api_audit() -> JSONResponse:
    return JSONResponse({"entries": _load_audit()})


@app.get("/", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    rep = _load_report()
    audit = _load_audit()
    s = rep.get("summary", {})
    invs = rep.get("investigations", [])
    pending = rep.get("pending_approvals", [])

    def badge(val: str) -> str:
        v = val.lower()
        if v in ("pass", "auto_released", "clean", "auto_executed"):
            cls = "ok"
        elif v in ("fail", "auto_quarantined", "malicious"):
            cls = "bad"
        else:
            cls = "warn"
        return f'<span class="pill {cls}">{val.upper()}</span>'

    rows_html = []
    for inv in invs:
        h = inv["headers"]
        d = inv["disposition"]
        u = inv["urls"]["urls"][0] if inv["urls"]["urls"] else None
        a = inv["attachments"]["attachments"][0] if inv["attachments"]["attachments"] else None
        url_cell = (
            f'<code>{u["hostname"]}</code><br><span class="muted">Age: {u["age_days"]}d · Hops: {u["redirect_hops"]} -> {u["final_domain"]}</span>'
            if u else '<span class="muted">None</span>'
        )
        att_cell = (
            f'<code>{a["filename"]}</code><br><span class="muted">{a["hash_verdict"].upper()} · {a["detections"]} AV hits · Entropy {a["entropy"]}</span>'
            if a else '<span class="muted">No Attachment</span>'
        )
        mismatch = '<div class="warn-line">Reply-To Mismatch: ' + h["reply_to"] + '</div>' if h["from"].split("@")[-1] != h["reply_to"].split("@")[-1] else ""
        rows_html.append(f"""
        <tr>
          <td><strong>{inv['email_id']}</strong><br><span class="muted">{inv['recipient']}</span></td>
          <td><strong>{inv['subject']}</strong><br><span class="muted">From: {h['from']}</span>{mismatch}</td>
          <td>SPF {badge(h['spf'])}<br>DKIM {badge(h['dkim'])}<br>DMARC {badge(h['dmarc'])}</td>
          <td>{url_cell}</td>
          <td>{att_cell}</td>
          <td><div class="score">{d['composite_risk_score']}/100</div>{badge(d['disposition'])}</td>
        </tr>""")

    pending_html = "".join(
        f"""<div class="gate-card">
          <div>
            <span class="pill warn">PENDING_HUMAN_APPROVAL</span>
            <strong style="margin-left:10px;">{p['action']}</strong>
            <span class="muted" style="margin-left:10px;">({p['email_id']})</span>
          </div>
          <div class="muted" style="margin-top:6px;">Scope: <code>{p['scope']}</code> — Requires Senior SOC Analyst sign-off before tenant-wide enforcement.</div>
        </div>"""
        for p in pending
    )

    audit_html = "".join(
        f"<tr><td><code>{e['timestamp']}</code></td><td><code>{e['tool']}</code></td><td><strong>{e['email_id']}</strong></td><td>{e['summary']}</td></tr>"
        for e in audit
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>PhishLens SOC Phishing Investigation Workbench — Emmanuel Corels Academy</title>
<style>
  :root {{
    --bg: #0b0f1e; --card: #131a31; --border: #263357;
    --text: #f1f5f9; --muted: #94a3b8;
    --amber: #f59e0b; --crimson: #f43f5e; --emerald: #10b981; --indigo: #818cf8;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; padding:26px 34px; background:var(--bg); color:var(--text); font-family:Inter, system-ui, sans-serif; font-size:18px; }}
  .header {{ display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid var(--border); padding-bottom:16px; margin-bottom:22px; }}
  .title {{ font-size:32px; font-weight:800; letter-spacing:-0.02em; }}
  .title span {{ color:var(--amber); }}
  .sub {{ color:var(--muted); font-size:16px; margin-top:4px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(5, 1fr); gap:16px; margin-bottom:24px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:16px 20px; }}
  .kpi-label {{ color:var(--muted); font-size:14px; text-transform:uppercase; letter-spacing:0.06em; }}
  .kpi-val {{ font-size:34px; font-weight:800; margin-top:6px; }}
  .panel {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:20px 22px; margin-bottom:22px; }}
  .panel h2 {{ margin:0 0 14px 0; font-size:21px; color:#e2e8f0; }}
  table {{ width:100%; border-collapse:collapse; }}
  th, td {{ text-align:left; padding:13px 12px; border-bottom:1px solid #1e2948; vertical-align:top; font-size:16px; }}
  th {{ color:var(--muted); font-size:13px; text-transform:uppercase; letter-spacing:0.06em; }}
  code {{ background:#090d1a; color:#fbbf24; padding:2px 7px; border-radius:6px; font-size:15px; }}
  .muted {{ color:var(--muted); font-size:14px; }}
  .pill {{ display:inline-block; padding:3px 10px; border-radius:999px; font-size:13px; font-weight:700; margin:2px 0; }}
  .pill.ok {{ background:rgba(16,185,129,0.18); color:#34d399; border:1px solid rgba(52,211,153,0.45); }}
  .pill.bad {{ background:rgba(244,63,94,0.18); color:#fb7185; border:1px solid rgba(251,113,133,0.45); }}
  .pill.warn {{ background:rgba(245,158,11,0.18); color:#fbbf24; border:1px solid rgba(251,191,36,0.45); }}
  .score {{ font-size:22px; font-weight:800; margin-bottom:4px; }}
  .warn-line {{ color:#fb7185; font-size:14px; font-weight:600; margin-top:4px; }}
  .gate-card {{ background:#0f162a; border:1px solid rgba(245,158,11,0.45); border-radius:10px; padding:14px 16px; margin-bottom:10px; }}
</style>
</head>
<body>
  <div class="header">
    <div>
      <div class="title"><span>PhishLens</span> SOC Phishing Investigation Workbench</div>
      <div class="sub">Batch {rep.get('batch_id')} · Tenant {rep.get('tenant')} ({rep.get('tenant_mailboxes')} mailboxes) · Emmanuel Corels Academy</div>
    </div>
    <div class="pill ok">4 MCP TOOLS CONNECTED · PORT 8038</div>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="kpi-label">Emails Investigated</div><div class="kpi-val" style="color:var(--indigo);">{s.get('total_emails', 0)}</div></div>
    <div class="kpi"><div class="kpi-label">Auto-Released Clean</div><div class="kpi-val" style="color:var(--emerald);">{s.get('auto_released', 0)}</div></div>
    <div class="kpi"><div class="kpi-label">Auto-Quarantined Phish</div><div class="kpi-val" style="color:var(--crimson);">{s.get('auto_quarantined', 0)}</div></div>
    <div class="kpi"><div class="kpi-label">Held for Analyst Review</div><div class="kpi-val" style="color:var(--amber);">{s.get('held_for_review', 0)}</div></div>
    <div class="kpi"><div class="kpi-label">Pending Human Approval</div><div class="kpi-val" style="color:var(--amber);">{s.get('pending_human_approval', 0)}</div></div>
  </div>

  <div class="panel">
    <h2>Email Header Auth, Lookalike URL &amp; Payload Investigation Matrix</h2>
    <table>
      <thead>
        <tr>
          <th>Email ID</th>
          <th>Subject &amp; Sender Alignment</th>
          <th>Auth Badges</th>
          <th>Decoded URL &amp; Redirects</th>
          <th>Attachment Payload</th>
          <th>Composite Verdict</th>
        </tr>
      </thead>
      <tbody>{''.join(rows_html)}</tbody>
    </table>
  </div>

  <div class="panel">
    <h2>Human-in-the-Loop Tenant-Wide Enforcement Queue</h2>
    {pending_html}
  </div>

  <div class="panel">
    <h2>Live MCP Tool Audit Trail ({len(audit)} Invocations)</h2>
    <table>
      <thead><tr><th>Timestamp</th><th>MCP Tool</th><th>Email ID</th><th>Summary</th></tr></thead>
      <tbody>{audit_html}</tbody>
    </table>
  </div>
</body>
</html>"""
    return HTMLResponse(html)
