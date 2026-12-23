#!/usr/bin/env python3
"""ReconGuard 4K Interactive FastAPI Web Workbench on 127.0.0.1:8043."""

from __future__ import annotations

import json
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from mcp_recon_server import (
    DB_PATH,
    detect_expense_anomalies,
    generate_audit_reconciliation_report,
    ingest_and_match_expenses,
    init_db,
    route_reconciliation_decisions,
)

app = FastAPI(title="ReconGuard Expense Reconciliation Workbench")


@app.get("/api/state")
def get_state():
    conn = init_db(DB_PATH, reset=False)
    recs = [dict(r) for r in conn.execute("SELECT * FROM reconciliations ORDER BY txn_id").fetchall()]
    for r in recs:
        r["anomalies"] = json.loads(r["anomalies_json"])
    audit = [dict(a) for a in conn.execute("SELECT * FROM audit_trail ORDER BY seq").fetchall()]
    conn.close()
    report = generate_audit_reconciliation_report()
    return {"report": report, "reconciliations": recs, "audit_trail": audit}


@app.post("/api/reconcile")
def run_reconcile():
    s1 = ingest_and_match_expenses()
    s2 = detect_expense_anomalies(s1["items"])
    route_reconciliation_decisions(s2["items"], reset=True)
    return get_state()


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>ReconGuard — Expense Reconciliation & Audit Trail Workbench</title>
<style>
  :root {
    --bg: #0b1120;
    --panel: #111b30;
    --border: #243656;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --cobalt: #38bdf8;
    --amber: #f59e0b;
    --green: #10b981;
    --coral: #f43f5e;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: radial-gradient(circle at top right, #162849 0%, var(--bg) 55%);
    color: var(--text);
    padding: 26px 34px 48px;
    line-height: 1.45;
  }
  header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 18px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 22px;
  }
  .brand h1 { font-size: 28px; font-weight: 800; letter-spacing: -0.02em; color: #f8fafc; }
  .brand h1 span { color: var(--cobalt); }
  .brand p { color: var(--muted); font-size: 14px; margin-top: 4px; }
  .actions { display: flex; gap: 12px; align-items: center; }
  .btn {
    background: linear-gradient(135deg, #0284c7, #2563eb);
    color: #fff;
    border: none;
    border-radius: 10px;
    padding: 12px 22px;
    font-size: 15px;
    font-weight: 700;
    cursor: pointer;
    box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35);
  }
  .pill-chain {
    padding: 8px 14px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
    border: 1px solid var(--green);
    background: rgba(16, 185, 129, 0.14);
    color: #6ee7b7;
  }
  .kpis {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
    margin-bottom: 22px;
  }
  .kpi {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 18px 20px;
  }
  .kpi .label { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 700; }
  .kpi .val { font-size: 28px; font-weight: 800; margin-top: 6px; }
  .kpi .sub { font-size: 13px; color: var(--muted); margin-top: 4px; }
  .val.green { color: #34d399; }
  .val.coral { color: #fb7185; }
  .val.cobalt { color: #38bdf8; }
  .val.amber { color: #fbbf24; }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 18px 20px;
    margin-bottom: 20px;
  }
  .card h2 { font-size: 17px; font-weight: 700; margin-bottom: 14px; color: #f8fafc; display: flex; justify-content: space-between; }
  table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
  th {
    text-align: left;
    color: var(--muted);
    font-size: 11.5px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    padding: 10px 10px;
    border-bottom: 1px solid var(--border);
  }
  td { padding: 10px 10px; border-bottom: 1px solid rgba(36, 54, 86, 0.55); vertical-align: middle; }
  tr:last-child td { border-bottom: none; }
  .badge {
    display: inline-block;
    padding: 3px 9px;
    border-radius: 6px;
    font-size: 11.5px;
    font-weight: 700;
  }
  .badge.ok { background: rgba(16, 185, 129, 0.16); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.4); }
  .badge.quar { background: rgba(244, 63, 94, 0.16); color: #fb7185; border: 1px solid rgba(244, 63, 94, 0.45); }
  .flag {
    display: inline-block;
    margin: 2px 4px 2px 0;
    padding: 2px 7px;
    border-radius: 5px;
    font-size: 11px;
    font-weight: 600;
    background: rgba(245, 158, 11, 0.16);
    color: #fcd34d;
    border: 1px solid rgba(245, 158, 11, 0.4);
  }
  .mono { font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; font-size: 12px; color: #93c5fd; }
  .empty { text-align: center; padding: 28px; color: var(--muted); }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>Recon<span>Guard</span> — Expense Reconciliation &amp; Audit Workbench</h1>
      <p>Emmanuel Corels Academy · FastMCP 4-Tool Deterministic Finance Pipeline · Port 8043</p>
    </div>
    <div class="actions">
      <div id="chainPill" class="pill-chain">SHA-256 Chain: READY</div>
      <button id="runBtn" class="btn" onclick="runReconcile()">Run Reconciliation Batch (R)</button>
    </div>
  </header>

  <section class="kpis">
    <div class="kpi">
      <div class="label">Total Batch Processed</div>
      <div id="kpiBatch" class="val cobalt">$0.00</div>
      <div id="kpiBatchSub" class="sub">0 corporate card charges</div>
    </div>
    <div class="kpi">
      <div class="label">Auto-Approved (Clean)</div>
      <div id="kpiApproved" class="val green">$0.00</div>
      <div id="kpiApprovedSub" class="sub">0 matched &amp; policy-clean</div>
    </div>
    <div class="kpi">
      <div class="label">Quarantined (Blocked)</div>
      <div id="kpiQuar" class="val coral">$0.00</div>
      <div id="kpiQuarSub" class="sub">0 routed to human review</div>
    </div>
    <div class="kpi">
      <div class="label">Audit Trail Integrity</div>
      <div id="kpiChain" class="val amber">0 Entries</div>
      <div id="kpiTip" class="sub mono">Genesis: 00000000...</div>
    </div>
  </section>

  <section class="card">
    <h2><span>Corporate Card Reconciliation &amp; Anomaly Detection</span><span class="mono">Decimal(0.01) Exact Match</span></h2>
    <table>
      <thead>
        <tr>
          <th>TXN ID</th><th>Employee</th><th>Vendor</th><th>Date / Time</th><th>Category</th><th>Amount</th><th>Receipt</th><th>Decision</th><th>Anomaly Flags</th>
        </tr>
      </thead>
      <tbody id="txnBody">
        <tr><td colspan="9" class="empty">Click "Run Reconciliation Batch" (or press R) to execute all 4 FastMCP tools.</td></tr>
      </tbody>
    </table>
  </section>

  <section class="card">
    <h2><span>Tamper-Evident SHA-256 Hash-Chained Audit Trail</span><span class="mono">Append-Only SQLite Ledger</span></h2>
    <table>
      <thead>
        <tr>
          <th>Seq</th><th>TXN ID</th><th>Decision</th><th>Amount</th><th>Previous Hash</th><th>Entry SHA-256 Hash</th>
        </tr>
      </thead>
      <tbody id="auditBody">
        <tr><td colspan="6" class="empty">No audit entries recorded yet.</td></tr>
      </tbody>
    </table>
  </section>

<script>
function fmtMoney(s) {
  return '$' + Number(s).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
}
function render(data) {
  const r = data.report;
  document.getElementById('kpiBatch').textContent = fmtMoney(r.batch_total_usd);
  document.getElementById('kpiBatchSub').textContent = r.total_transactions + ' corporate card charges (' + r.matched_count + ' matched)';
  document.getElementById('kpiApproved').textContent = fmtMoney(r.approved_total_usd);
  document.getElementById('kpiApprovedSub').textContent = r.approved_count + ' matched & policy-clean';
  document.getElementById('kpiQuar').textContent = fmtMoney(r.quarantined_total_usd);
  document.getElementById('kpiQuarSub').textContent = r.quarantined_count + ' routed to human finance review';
  document.getElementById('kpiChain').textContent = r.chain_valid ? (r.audit_entries + ' Entries · VALID') : 'TAMPER DETECTED';
  document.getElementById('kpiTip').textContent = 'Tip: ' + r.chain_tip_hash.slice(0, 18) + '...';
  document.getElementById('chainPill').textContent = r.chain_valid ? ('SHA-256 Chain: VERIFIED (' + r.audit_entries + ')') : 'SHA-256 Chain: BROKEN';

  const tb = document.getElementById('txnBody');
  if (!data.reconciliations.length) {
    tb.innerHTML = '<tr><td colspan="9" class="empty">Click "Run Reconciliation Batch" (or press R) to execute all 4 FastMCP tools.</td></tr>';
  } else {
    tb.innerHTML = data.reconciliations.map(function(row) {
      const cls = row.status === 'AUTO_APPROVED' ? 'ok' : 'quar';
      const flags = row.anomalies.length
        ? row.anomalies.map(function(f) { return '<span class="flag">' + f + '</span>'; }).join('')
        : '<span class="badge ok">CLEAN_MATCH</span>';
      return '<tr>' +
        '<td class="mono">' + row.txn_id + '</td>' +
        '<td>' + row.employee_name + ' <span class="mono">(' + row.employee_id + ')</span></td>' +
        '<td><strong>' + row.vendor + '</strong></td>' +
        '<td class="mono">' + row.txn_date + ' ' + row.txn_time + '</td>' +
        '<td>' + row.category + '</td>' +
        '<td class="mono"><strong>' + fmtMoney(row.amount) + '</strong></td>' +
        '<td class="mono">' + (row.receipt_id || 'MISSING') + '</td>' +
        '<td><span class="badge ' + cls + '">' + row.status + '</span></td>' +
        '<td>' + flags + '</td>' +
      '</tr>';
    }).join('');
  }

  const ab = document.getElementById('auditBody');
  if (!data.audit_trail.length) {
    ab.innerHTML = '<tr><td colspan="6" class="empty">No audit entries recorded yet.</td></tr>';
  } else {
    ab.innerHTML = data.audit_trail.map(function(a) {
      const cls = a.decision === 'AUTO_APPROVED' ? 'ok' : 'quar';
      return '<tr>' +
        '<td class="mono">#' + a.seq + '</td>' +
        '<td class="mono">' + a.txn_id + '</td>' +
        '<td><span class="badge ' + cls + '">' + a.decision + '</span></td>' +
        '<td class="mono">' + fmtMoney(a.amount) + '</td>' +
        '<td class="mono">' + a.prev_hash.slice(0, 18) + '...</td>' +
        '<td class="mono">' + a.entry_hash.slice(0, 24) + '...</td>' +
      '</tr>';
    }).join('');
  }
}

async function loadState() {
  const res = await fetch('/api/state');
  render(await res.json());
}
async function runReconcile() {
  const btn = document.getElementById('runBtn');
  btn.textContent = 'Reconciling...';
  const res = await fetch('/api/reconcile', {method: 'POST'});
  render(await res.json());
  btn.textContent = 'Run Reconciliation Batch (R)';
}
document.addEventListener('keydown', function(e) {
  if (e.key.toLowerCase() === 'r') runReconcile();
});
loadState();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE
