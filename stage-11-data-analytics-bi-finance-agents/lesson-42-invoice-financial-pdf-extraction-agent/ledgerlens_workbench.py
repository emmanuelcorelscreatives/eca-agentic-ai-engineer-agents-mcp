#!/usr/bin/env python3
"""LedgerLens 4K Web Workbench (FastAPI on 127.0.0.1:8042)."""

import sqlite3
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from ledgerlens_agent import process_one_pdf
from mcp_ledgerlens_server import (
    LEDGER_DB,
    SAMPLES_DIR,
    generate_trial_balance_report,
    init_ledger_db,
    reset_ledger_db,
)

app = FastAPI(title="LedgerLens Financial Extraction Workbench")
init_ledger_db()


def fetch_state() -> dict:
    init_ledger_db()
    conn = sqlite3.connect(LEDGER_DB)
    conn.row_factory = sqlite3.Row
    try:
        docs = [dict(r) for r in conn.execute("SELECT * FROM processed_documents ORDER BY id ASC").fetchall()]
        quarantine = [dict(r) for r in conn.execute("SELECT * FROM quarantine_queue ORDER BY id ASC").fetchall()]
        audit = [dict(r) for r in conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 12").fetchall()]
    finally:
        conn.close()
    samples = sorted(p.name for p in SAMPLES_DIR.glob("*.pdf"))
    return {
        "samples": samples,
        "documents": docs,
        "quarantine": quarantine,
        "audit": audit,
        "trial_balance": generate_trial_balance_report(),
    }


@app.get("/api/state")
def api_state() -> dict:
    return fetch_state()


@app.post("/api/reset")
def api_reset() -> dict:
    reset_ledger_db()
    return fetch_state()


@app.post("/api/process-all")
def api_process_all() -> dict:
    reset_ledger_db()
    for p in sorted(SAMPLES_DIR.glob("*.pdf")):
        process_one_pdf(p.name)
    return fetch_state()


@app.post("/api/process/{filename}")
def api_process_one(filename: str) -> dict:
    process_one_pdf(filename)
    return fetch_state()


HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>LedgerLens · PDF to Validated Accounting Ledger Workbench</title>
<style>
  :root {
    --bg: #070d19;
    --panel: #0f172a;
    --border: #1e293b;
    --text: #f8fafc;
    --muted: #94a3b8;
    --emerald: #10b981;
    --amber: #f59e0b;
    --crimson: #ef4444;
    --sky: #38bdf8;
    --gold: #fbbf24;
  }
  * { box-sizing: border-box; font-family: 'Inter', 'DejaVu Sans', system-ui, sans-serif; }
  body { margin: 0; background: var(--bg); color: var(--text); padding: 28px 36px; }
  .topbar { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 18px; margin-bottom: 24px; }
  .brand h1 { margin: 0; font-size: 32px; letter-spacing: -0.02em; color: #ffffff; }
  .brand h1 span { color: var(--gold); }
  .brand p { margin: 6px 0 0; color: var(--muted); font-size: 16px; }
  .actions { display: flex; gap: 12px; align-items: center; }
  button { cursor: pointer; border: none; border-radius: 10px; padding: 13px 22px; font-size: 16px; font-weight: 700; transition: transform 0.12s ease; }
  button:hover { transform: translateY(-1px); }
  .btn-primary { background: linear-gradient(135deg, #059669, #10b981); color: #022c22; }
  .btn-secondary { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; margin-bottom: 24px; }
  .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 18px 22px; }
  .kpi .label { color: var(--muted); font-size: 14px; text-transform: uppercase; letter-spacing: 0.06em; }
  .kpi .val { font-size: 30px; font-weight: 800; margin-top: 8px; }
  .kpi.ok .val { color: var(--emerald); }
  .kpi.warn .val { color: var(--amber); }
  .kpi.err .val { color: var(--crimson); }
  .kpi.bal .val { color: var(--sky); }
  .grid { display: grid; grid-template-columns: 1.35fr 1fr; gap: 22px; }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; margin-bottom: 22px; }
  .card h2 { margin: 0 0 14px; font-size: 20px; color: #e2e8f0; display: flex; justify-content: space-between; align-items: center; }
  table { width: 100%; border-collapse: collapse; font-size: 15px; }
  th { text-align: left; color: var(--muted); font-weight: 600; padding: 10px 10px; border-bottom: 1px solid var(--border); }
  td { padding: 12px 10px; border-bottom: 1px solid #162033; vertical-align: top; }
  .mono { font-family: 'Cascadia Code', 'DejaVu Sans Mono', monospace; font-size: 14px; }
  .badge { display: inline-block; padding: 5px 11px; border-radius: 999px; font-size: 13px; font-weight: 800; letter-spacing: 0.03em; }
  .POSTED_TO_LEDGER { background: rgba(16,185,129,0.16); color: #34d399; border: 1px solid rgba(16,185,129,0.45); }
  .DUPLICATE_BLOCKED { background: rgba(245,158,11,0.16); color: #fbbf24; border: 1px solid rgba(245,158,11,0.45); }
  .QUARANTINE_REVIEW { background: rgba(239,68,68,0.16); color: #f87171; border: 1px solid rgba(239,68,68,0.45); }
  .reason { color: var(--muted); font-size: 13px; margin-top: 4px; }
  .tb-footer { display: flex; justify-content: space-between; padding-top: 14px; margin-top: 8px; border-top: 2px solid #334155; font-weight: 800; font-size: 16px; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>Ledger<span>Lens</span> · Financial Extraction &amp; Accounting Ledger Workbench</h1>
      <p>4-Tool FastMCP Server · Strict Pydantic Decimal Validation · Double-Entry SQLite Ledger · Port 8042</p>
    </div>
    <div class="actions">
      <button id="btnProcessAll" class="btn-primary" onclick="processAll()">Process All 4 Sample PDFs</button>
      <button id="btnReset" class="btn-secondary" onclick="resetLedger()">Reset Ledger</button>
    </div>
  </div>

  <div class="kpis">
    <div class="kpi ok"><div class="label">Posted to Ledger</div><div class="val" id="kPosted">0</div></div>
    <div class="kpi warn"><div class="label">Duplicates Blocked</div><div class="val" id="kDup">0</div></div>
    <div class="kpi err"><div class="label">Quarantined Anomalies</div><div class="val" id="kQuar">0</div></div>
    <div class="kpi bal"><div class="label">Trial Balance (DR = CR)</div><div class="val" id="kBal">$0.00 · BALANCED</div></div>
  </div>

  <div class="grid">
    <div>
      <div class="card">
        <h2>Document Intake &amp; Deterministic Validation Results</h2>
        <table>
          <thead><tr><th>PDF Document &amp; SHA-256</th><th>Invoice #</th><th>Stated Total</th><th>Gate Decision</th></tr></thead>
          <tbody id="docRows"><tr><td colspan="4" style="color:#64748b">Click "Process All 4 Sample PDFs" to run the LedgerLens MCP pipeline.</td></tr></tbody>
        </table>
      </div>

      <div class="card">
        <h2>Immutable SHA-256 Audit Trail</h2>
        <table>
          <thead><tr><th>Document</th><th>SHA-256</th><th>Outcome</th><th>Detail</th></tr></thead>
          <tbody id="auditRows"><tr><td colspan="4" style="color:#64748b">No audit events recorded yet.</td></tr></tbody>
        </table>
      </div>
    </div>

    <div>
      <div class="card">
        <h2>Double-Entry General Ledger Trial Balance</h2>
        <table>
          <thead><tr><th>Account</th><th>Debit (DR)</th><th>Credit (CR)</th></tr></thead>
          <tbody id="tbRows"><tr><td colspan="3" style="color:#64748b">No journal entries posted yet.</td></tr></tbody>
        </table>
        <div class="tb-footer">
          <span id="tbTotals">DR $0.00 | CR $0.00</span>
          <span id="tbStatus" style="color:#34d399">BALANCED ($0.00 DIFF)</span>
        </div>
      </div>

      <div class="card">
        <h2>Quarantine Review Queue (Math Mismatches)</h2>
        <table>
          <thead><tr><th>Invoice</th><th>Stated vs Computed</th><th>Delta</th></tr></thead>
          <tbody id="quarRows"><tr><td colspan="3" style="color:#64748b">No quarantined anomalies.</td></tr></tbody>
        </table>
      </div>
    </div>
  </div>

<script>
function badgeLabel(status) {
  if (status === 'POSTED_TO_LEDGER') return 'POSTED TO LEDGER';
  if (status === 'DUPLICATE_BLOCKED') return 'DUPLICATE BLOCKED';
  return 'MATH MISMATCH QUARANTINED';
}

function renderState(s) {
  const tb = s.trial_balance;
  document.getElementById('kPosted').textContent = tb.posted_count;
  document.getElementById('kDup').textContent = tb.duplicate_blocked_count;
  document.getElementById('kQuar').textContent = tb.quarantined_count;
  document.getElementById('kBal').textContent = '$' + tb.total_debits + (tb.is_balanced ? ' · BALANCED' : ' · UNBALANCED');

  const docRows = document.getElementById('docRows');
  if (!s.documents.length) {
    docRows.innerHTML = '<tr><td colspan="4" style="color:#64748b">Click "Process All 4 Sample PDFs" to run the LedgerLens MCP pipeline.</td></tr>';
  } else {
    docRows.innerHTML = s.documents.map(d =>
      '<tr>' +
      '<td><div class="mono">' + d.source_file + '</div><div class="reason mono">sha256: ' + d.sha256_hash.slice(0,12) + ' · ' + d.vendor_name + '</div></td>' +
      '<td class="mono">' + d.invoice_number + '</td>' +
      '<td class="mono">$' + d.stated_total + '</td>' +
      '<td><span class="badge ' + d.status + '">' + badgeLabel(d.status) + '</span><div class="reason">' + d.reason + '</div></td>' +
      '</tr>'
    ).join('');
  }

  const tbRows = document.getElementById('tbRows');
  if (!tb.accounts.length) {
    tbRows.innerHTML = '<tr><td colspan="3" style="color:#64748b">No journal entries posted yet.</td></tr>';
  } else {
    tbRows.innerHTML = tb.accounts.map(a =>
      '<tr>' +
      '<td><span class="mono" style="color:#38bdf8">' + a.account_code + '</span> ' + a.account_name + '</td>' +
      '<td class="mono">$' + a.debit + '</td>' +
      '<td class="mono">$' + a.credit + '</td>' +
      '</tr>'
    ).join('');
  }
  document.getElementById('tbTotals').textContent = 'DR $' + tb.total_debits + ' | CR $' + tb.total_credits;
  document.getElementById('tbStatus').textContent = tb.is_balanced ? 'BALANCED ($' + tb.difference + ' DIFF)' : 'UNBALANCED';

  const quarRows = document.getElementById('quarRows');
  if (!s.quarantine.length) {
    quarRows.innerHTML = '<tr><td colspan="3" style="color:#64748b">No quarantined anomalies.</td></tr>';
  } else {
    quarRows.innerHTML = s.quarantine.map(q =>
      '<tr>' +
      '<td class="mono">' + q.invoice_number + '<div class="reason">' + q.vendor_name + '</div></td>' +
      '<td class="mono">Stated $' + q.stated_total + '<br/>True $' + q.computed_total + '</td>' +
      '<td class="mono" style="color:#f87171;font-weight:800">' + q.discrepancy + '</td>' +
      '</tr>'
    ).join('');
  }

  const auditRows = document.getElementById('auditRows');
  if (!s.audit.length) {
    auditRows.innerHTML = '<tr><td colspan="4" style="color:#64748b">No audit events recorded yet.</td></tr>';
  } else {
    auditRows.innerHTML = s.audit.map(a =>
      '<tr>' +
      '<td class="mono">' + a.source_file + '</td>' +
      '<td class="mono">' + a.sha256_prefix + '</td>' +
      '<td><span class="badge ' + a.outcome + '">' + badgeLabel(a.outcome) + '</span></td>' +
      '<td style="color:#cbd5e1;font-size:13px">' + a.detail + '</td>' +
      '</tr>'
    ).join('');
  }
}

async function refresh() {
  const r = await fetch('/api/state');
  renderState(await r.json());
}
async function processAll() {
  const r = await fetch('/api/process-all', { method: 'POST' });
  renderState(await r.json());
}
async function resetLedger() {
  const r = await fetch('/api/reset', { method: 'POST' });
  renderState(await r.json());
}
document.addEventListener('keydown', (e) => {
  if (e.key === 'p' || e.key === 'P') processAll();
  if (e.key === 'r' || e.key === 'R') resetLedger();
});
refresh();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(HTML_PAGE)
