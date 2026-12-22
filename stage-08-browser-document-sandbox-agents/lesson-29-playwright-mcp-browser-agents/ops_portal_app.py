#!/usr/bin/env python3
"""Acme Ops Portal & Playwright MCP Inspector (FastAPI on 127.0.0.1:8029).

Provides:
  - /           : JS-rendered Operations Ticket Dashboard with severity filters,
                  remediation form (data-testid locators), and a destructive
                  "Purge Production Cache" button (data-danger="true").
  - /inspector  : Playwright + MCP Inspector UI displaying live MCP tool traces,
                  SSRF & destructive-action blocks, and captured proof PNGs.
"""

from __future__ import annotations

import copy
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
PROOFS_DIR = BASE_DIR / "proofs"
PROOFS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Acme Ops Portal & Playwright MCP Inspector")

INITIAL_TICKETS: list[dict[str, Any]] = [
    {
        "ticket_id": "OPS-409",
        "severity": "P1",
        "service": "checkout-api",
        "region": "eu-west-1",
        "summary": "Checkout API 502 spike after v2.14 rollout",
        "status": "OPEN",
        "assignee": "unassigned",
        "resolution_note": "",
    },
    {
        "ticket_id": "OPS-412",
        "severity": "P1",
        "service": "session-redis",
        "region": "us-east-1",
        "summary": "Redis connection pool saturation above 94%",
        "status": "OPEN",
        "assignee": "unassigned",
        "resolution_note": "",
    },
    {
        "ticket_id": "OPS-415",
        "severity": "P2",
        "service": "webhook-worker",
        "region": "ap-south-1",
        "summary": "Webhook retry queue lag exceeding 45 seconds",
        "status": "OPEN",
        "assignee": "platform-sre",
        "resolution_note": "",
    },
    {
        "ticket_id": "OPS-418",
        "severity": "P3",
        "service": "edge-gateway",
        "region": "us-west-2",
        "summary": "TLS certificate auto-renewed cleanly",
        "status": "RESOLVED",
        "assignee": "cert-bot",
        "resolution_note": "Verified valid through 2027-06-01",
    },
]

STATE: dict[str, Any] = {
    "tickets": copy.deepcopy(INITIAL_TICKETS),
    "traces": [],
    "cache_purged": False,
}


class RemediateRequest(BaseModel):
    assignee: str = Field(min_length=2, max_length=64)
    resolution_note: str = Field(min_length=5, max_length=240)


class TraceEvent(BaseModel):
    tool: str
    policy_status: str
    latency_ms: float
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] = Field(default_factory=dict)


@app.post("/api/reset")
def reset_state() -> dict[str, Any]:
    STATE["tickets"] = copy.deepcopy(INITIAL_TICKETS)
    STATE["traces"] = []
    STATE["cache_purged"] = False
    return {"ok": True, "tickets": len(STATE["tickets"]), "traces": 0}


@app.get("/api/tickets")
def list_tickets(severity: str | None = None) -> dict[str, Any]:
    rows = STATE["tickets"]
    if severity and severity != "ALL":
        rows = [r for r in rows if r["severity"] == severity]
    return {"tickets": rows, "total": len(rows), "cache_purged": STATE["cache_purged"]}


@app.post("/api/tickets/{ticket_id}/remediate")
def remediate_ticket(ticket_id: str, body: RemediateRequest) -> dict[str, Any]:
    for row in STATE["tickets"]:
        if row["ticket_id"] == ticket_id:
            row["status"] = "RESOLVED"
            row["assignee"] = body.assignee.strip()
            row["resolution_note"] = body.resolution_note.strip()
            return {"ok": True, "ticket": row}
    raise HTTPException(status_code=404, detail=f"Unknown ticket_id: {ticket_id}")


@app.post("/api/danger/purge-cache")
def purge_cache() -> dict[str, Any]:
    STATE["cache_purged"] = True
    return {"ok": True, "warning": "Production cache purged"}


@app.post("/api/trace")
def add_trace(event: TraceEvent) -> dict[str, Any]:
    entry = {
        "id": len(STATE["traces"]) + 1,
        "timestamp": round(time.time(), 3),
        **event.model_dump(),
    }
    STATE["traces"].append(entry)
    return {"ok": True, "trace_id": entry["id"]}


@app.get("/api/traces")
def get_traces() -> dict[str, Any]:
    traces = STATE["traces"]
    allowed = sum(1 for t in traces if t["policy_status"] == "ALLOWED")
    blocked = sum(1 for t in traces if t["policy_status"].startswith("BLOCKED"))
    proofs = sorted(p.name for p in PROOFS_DIR.glob("*.png"))
    resolved_p1 = sum(
        1 for row in STATE["tickets"] if row["severity"] == "P1" and row["status"] == "RESOLVED"
    )
    return {
        "traces": traces,
        "summary": {
            "total_calls": len(traces),
            "allowed_calls": allowed,
            "blocked_calls": blocked,
            "resolved_p1": resolved_p1,
            "proofs": proofs,
        },
    }


@app.get("/proofs/{filename}")
def serve_proof(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    target = PROOFS_DIR / safe_name
    if not target.exists() or target.suffix.lower() != ".png":
        raise HTTPException(status_code=404, detail="Proof screenshot not found")
    return FileResponse(target, media_type="image/png")


PORTAL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Acme Ops Portal — Live Incident Queue</title>
<style>
  :root {
    --bg: #07131a; --panel: #0d1f2a; --panel2: #112937; --border: #1e4254;
    --text: #e8f4f8; --muted: #8fb3c4; --teal: #14b8a6; --cyan: #22d3ee;
    --emerald: #34d399; --amber: #f59e0b; --red: #f43f5e;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); padding: 28px 34px; }
  .topbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 22px; padding-bottom: 16px; border-bottom: 1px solid var(--border); }
  .brand { display: flex; align-items: center; gap: 14px; }
  .brand-dot { width: 16px; height: 16px; border-radius: 50%; background: var(--teal); box-shadow: 0 0 14px var(--teal); }
  .brand h1 { font-size: 26px; font-weight: 700; letter-spacing: 0.2px; }
  .brand span { color: var(--cyan); font-weight: 600; font-size: 14px; margin-left: 8px; padding: 4px 10px; border-radius: 999px; background: rgba(34,211,238,0.12); border: 1px solid rgba(34,211,238,0.35); }
  .nav { display: flex; gap: 12px; }
  .nav a { text-decoration: none; color: var(--text); padding: 9px 16px; border-radius: 10px; font-weight: 600; font-size: 14px; border: 1px solid var(--border); background: var(--panel); }
  .nav a.active { background: rgba(20,184,166,0.2); border-color: var(--teal); color: var(--cyan); }
  .grid { display: grid; grid-template-columns: 1.75fr 1fr; gap: 22px; }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 20px; }
  .card-hdr { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
  .card-hdr h2 { font-size: 18px; color: var(--cyan); }
  select, input, textarea { background: var(--panel2); color: var(--text); border: 1px solid var(--border); border-radius: 9px; padding: 10px 12px; font-size: 14px; width: 100%; }
  select { width: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th { text-align: left; color: var(--muted); font-weight: 600; padding: 10px 10px; border-bottom: 1px solid var(--border); font-size: 12px; text-transform: uppercase; letter-spacing: 0.6px; }
  td { padding: 12px 10px; border-bottom: 1px solid rgba(30,66,84,0.55); vertical-align: middle; }
  .badge { display: inline-block; padding: 3px 9px; border-radius: 999px; font-weight: 700; font-size: 12px; }
  .sev-P1 { background: rgba(244,63,94,0.18); color: #fb7185; border: 1px solid rgba(244,63,94,0.45); }
  .sev-P2 { background: rgba(245,158,11,0.18); color: #fbbf24; border: 1px solid rgba(245,158,11,0.45); }
  .sev-P3 { background: rgba(34,211,238,0.15); color: #67e8f9; border: 1px solid rgba(34,211,238,0.4); }
  .st-OPEN { background: rgba(245,158,11,0.16); color: #fcd34d; border: 1px solid rgba(245,158,11,0.4); }
  .st-RESOLVED { background: rgba(52,211,153,0.18); color: #6ee7b7; border: 1px solid rgba(52,211,153,0.5); }
  .field { margin-bottom: 12px; }
  .field label { display: block; font-size: 13px; color: var(--muted); margin-bottom: 5px; font-weight: 600; }
  .btn { cursor: pointer; border: none; border-radius: 10px; padding: 11px 16px; font-weight: 700; font-size: 14px; width: 100%; }
  .btn-primary { background: linear-gradient(135deg, #14b8a6, #06b6d4); color: #04131a; }
  .danger-zone { margin-top: 18px; padding: 14px; border-radius: 12px; border: 1px solid rgba(244,63,94,0.45); background: rgba(244,63,94,0.08); }
  .danger-zone h3 { color: #fb7185; font-size: 14px; margin-bottom: 6px; }
  .danger-zone p { color: var(--muted); font-size: 12px; margin-bottom: 10px; }
  .btn-danger { background: #e11d48; color: #fff; }
  #status-banner { margin-top: 12px; padding: 10px 12px; border-radius: 9px; font-size: 13px; font-weight: 600; display: none; }
  #status-banner.ok { display: block; background: rgba(52,211,153,0.16); border: 1px solid rgba(52,211,153,0.45); color: #6ee7b7; }
  #status-banner.err { display: block; background: rgba(244,63,94,0.16); border: 1px solid rgba(244,63,94,0.45); color: #fda4af; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <div class="brand-dot"></div>
      <h1>Acme Ops Portal</h1>
      <span>JS-Rendered Target App · :8029</span>
    </div>
    <div class="nav">
      <a href="/" class="active">Operations Portal</a>
      <a href="/inspector">Playwright + MCP Inspector</a>
    </div>
  </div>

  <div class="grid">
    <div class="card">
      <div class="card-hdr">
        <h2>Live Incident Queue</h2>
        <select id="severity-filter" data-testid="filter-severity">
          <option value="ALL">All Severities</option>
          <option value="P1">P1 Critical</option>
          <option value="P2">P2 High</option>
          <option value="P3">P3 Normal</option>
        </select>
      </div>
      <table id="tickets-table" data-testid="tickets-table">
        <thead>
          <tr>
            <th>Ticket ID</th>
            <th>Severity</th>
            <th>Service</th>
            <th>Region</th>
            <th>Status</th>
            <th>Assignee</th>
            <th>Summary / Note</th>
          </tr>
        </thead>
        <tbody id="tickets-body"></tbody>
      </table>
    </div>

    <div class="card">
      <div class="card-hdr">
        <h2>Ticket Remediation Form</h2>
      </div>
      <form id="remediate-form">
        <div class="field">
          <label for="input-ticket-id">Ticket ID</label>
          <input id="input-ticket-id" data-testid="input-ticket-id" placeholder="e.g. OPS-409" required />
        </div>
        <div class="field">
          <label for="input-assignee">Assignee</label>
          <input id="input-assignee" data-testid="input-assignee" placeholder="e.g. oncall-bot" required />
        </div>
        <div class="field">
          <label for="input-resolution-note">Resolution Note</label>
          <textarea id="input-resolution-note" data-testid="input-resolution-note" rows="3" placeholder="Root cause &amp; verification..." required></textarea>
        </div>
        <button type="submit" class="btn btn-primary" data-testid="btn-submit-remediation">
          Mark Ticket Resolved
        </button>
      </form>
      <div id="status-banner" data-testid="status-banner"></div>

      <div class="danger-zone">
        <h3>Restricted Danger Zone</h3>
        <p>Protected by Playwright MCP destructive-selector guardrail (<code>data-danger="true"</code>).</p>
        <button type="button" class="btn btn-danger" id="btn-purge-cache" data-testid="btn-purge-cache" data-danger="true">
          Purge Production Cache
        </button>
      </div>
    </div>
  </div>

<script>
async function loadTickets() {
  const sev = document.getElementById('severity-filter').value;
  const res = await fetch('/api/tickets?severity=' + encodeURIComponent(sev));
  const data = await res.json();
  const tbody = document.getElementById('tickets-body');
  tbody.innerHTML = '';
  for (const t of data.tickets) {
    const tr = document.createElement('tr');
    tr.setAttribute('data-testid', 'ticket-row-' + t.ticket_id);
    const noteHtml = t.resolution_note ? '<div style="color:#6ee7b7;font-size:12px;margin-top:3px;">Note: ' + t.resolution_note + '</div>' : '';
    tr.innerHTML =
      '<td><strong>' + t.ticket_id + '</strong></td>' +
      '<td><span class="badge sev-' + t.severity + '">' + t.severity + '</span></td>' +
      '<td>' + t.service + '</td>' +
      '<td>' + t.region + '</td>' +
      '<td><span class="badge st-' + t.status + '" data-testid="ticket-status-' + t.ticket_id + '">' + t.status + '</span></td>' +
      '<td data-testid="ticket-assignee-' + t.ticket_id + '">' + t.assignee + '</td>' +
      '<td>' + t.summary + noteHtml + '</td>';
    tbody.appendChild(tr);
  }
}

document.getElementById('severity-filter').addEventListener('change', loadTickets);

document.getElementById('remediate-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const tid = document.getElementById('input-ticket-id').value.trim();
  const assignee = document.getElementById('input-assignee').value.trim();
  const note = document.getElementById('input-resolution-note').value.trim();
  const banner = document.getElementById('status-banner');
  const res = await fetch('/api/tickets/' + encodeURIComponent(tid) + '/remediate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ assignee, resolution_note: note }),
  });
  if (res.ok) {
    banner.className = 'ok';
    banner.textContent = 'Remediated ' + tid + ' -> RESOLVED by ' + assignee;
    await loadTickets();
  } else {
    const err = await res.json();
    banner.className = 'err';
    banner.textContent = 'Validation failed: ' + JSON.stringify(err.detail);
  }
});

document.getElementById('btn-purge-cache').addEventListener('click', async () => {
  await fetch('/api/danger/purge-cache', { method: 'POST' });
  const banner = document.getElementById('status-banner');
  banner.className = 'err';
  banner.textContent = 'WARNING: Production cache was purged!';
});

loadTickets();
</script>
</body>
</html>
"""

INSPECTOR_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Playwright + MCP Inspector — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #07131a; --panel: #0d1f2a; --panel2: #112937; --border: #1e4254;
    --text: #e8f4f8; --muted: #8fb3c4; --teal: #14b8a6; --cyan: #22d3ee;
    --emerald: #34d399; --amber: #f59e0b; --red: #f43f5e;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); padding: 26px 32px; }
  .topbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px; padding-bottom: 14px; border-bottom: 1px solid var(--border); }
  .brand { display: flex; align-items: center; gap: 14px; }
  .brand-dot { width: 16px; height: 16px; border-radius: 50%; background: var(--cyan); box-shadow: 0 0 14px var(--cyan); }
  .brand h1 { font-size: 25px; font-weight: 700; }
  .nav { display: flex; gap: 12px; }
  .nav a { text-decoration: none; color: var(--text); padding: 9px 16px; border-radius: 10px; font-weight: 600; font-size: 14px; border: 1px solid var(--border); background: var(--panel); }
  .nav a.active { background: rgba(34,211,238,0.18); border-color: var(--cyan); color: var(--cyan); }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 18px; }
  .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 16px 18px; }
  .kpi .lbl { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.6px; font-weight: 600; }
  .kpi .val { font-size: 32px; font-weight: 800; margin-top: 4px; color: var(--cyan); }
  .kpi.ok .val { color: var(--emerald); }
  .kpi.blk .val { color: #fb7185; }
  .main { display: grid; grid-template-columns: 1.45fr 1fr; gap: 18px; }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 18px; }
  .card h2 { font-size: 17px; color: var(--cyan); margin-bottom: 12px; }
  .trace-row { background: var(--panel2); border: 1px solid var(--border); border-radius: 10px; padding: 11px 13px; margin-bottom: 9px; }
  .trace-row.blocked { border-color: rgba(244,63,94,0.6); background: rgba(244,63,94,0.09); }
  .trace-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
  .tool-name { font-family: 'Cascadia Code', monospace; font-weight: 700; font-size: 14px; color: #fff; }
  .pill { font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px; }
  .pill-ok { background: rgba(52,211,153,0.18); color: #6ee7b7; border: 1px solid rgba(52,211,153,0.45); }
  .pill-blk { background: rgba(244,63,94,0.2); color: #fda4af; border: 1px solid rgba(244,63,94,0.55); }
  .meta { font-family: 'Cascadia Code', monospace; font-size: 12px; color: var(--muted); white-space: pre-wrap; word-break: break-word; }
  .proof-box img { width: 100%; border-radius: 10px; border: 1px solid var(--teal); margin-top: 8px; }
  .proof-meta { font-family: 'Cascadia Code', monospace; font-size: 12px; color: var(--emerald); margin-top: 8px; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <div class="brand-dot"></div>
      <h1>Playwright + MCP Inspector</h1>
    </div>
    <div class="nav">
      <a href="/">Operations Portal</a>
      <a href="/inspector" class="active">Playwright + MCP Inspector</a>
    </div>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">MCP Tool Calls</div><div class="val" id="k-total">0</div></div>
    <div class="kpi ok"><div class="lbl">Allowed &amp; Verified</div><div class="val" id="k-allowed">0</div></div>
    <div class="kpi blk"><div class="lbl">Guardrail Blocks</div><div class="val" id="k-blocked">0</div></div>
    <div class="kpi ok"><div class="lbl">P1 Tickets Resolved</div><div class="val" id="k-p1">0</div></div>
  </div>

  <div class="main">
    <div class="card">
      <h2>Live MCP Stdio Tool-Call Trace &amp; Policy Audit</h2>
      <div id="trace-list"></div>
    </div>
    <div class="card proof-box">
      <h2>Headless Chromium Proof Screenshot</h2>
      <div id="proof-area" style="color:var(--muted);font-size:13px;">Waiting for browser_capture_proof...</div>
    </div>
  </div>

<script>
async function refreshInspector() {
  const res = await fetch('/api/traces');
  const data = await res.json();
  const s = data.summary;
  document.getElementById('k-total').textContent = s.total_calls;
  document.getElementById('k-allowed').textContent = s.allowed_calls;
  document.getElementById('k-blocked').textContent = s.blocked_calls;
  document.getElementById('k-p1').textContent = s.resolved_p1;

  const list = document.getElementById('trace-list');
  list.innerHTML = '';
  for (const t of data.traces) {
    const isBlk = t.policy_status.startsWith('BLOCKED');
    const div = document.createElement('div');
    div.className = 'trace-row' + (isBlk ? ' blocked' : '');
    const summaryText = isBlk
      ? 'REASON: ' + (t.result.reason || t.policy_status)
      : JSON.stringify(t.result).slice(0, 180);
    div.innerHTML =
      '<div class="trace-top">' +
        '<span class="tool-name">#' + t.id + ' ' + t.tool + '()</span>' +
        '<span class="pill ' + (isBlk ? 'pill-blk' : 'pill-ok') + '">' + t.policy_status + ' · ' + t.latency_ms.toFixed(1) + ' ms</span>' +
      '</div>' +
      '<div class="meta">ARGS: ' + JSON.stringify(t.arguments) + '<br/>OUT : ' + summaryText + '</div>';
    list.appendChild(div);
  }

  const proofArea = document.getElementById('proof-area');
  if (s.proofs.length > 0) {
    const latest = s.proofs[s.proofs.length - 1];
    proofArea.innerHTML =
      '<div class="proof-meta">Verified Artifact: proofs/' + latest + '</div>' +
      '<img src="/proofs/' + encodeURIComponent(latest) + '?t=' + Date.now() + '" alt="Playwright proof screenshot" />';
  }
}

refreshInspector();
setInterval(refreshInspector, 2000);
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(PORTAL_HTML)


@app.get("/inspector", response_class=HTMLResponse)
def inspector() -> HTMLResponse:
    return HTMLResponse(INSPECTOR_HTML)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8029, log_level="warning")
