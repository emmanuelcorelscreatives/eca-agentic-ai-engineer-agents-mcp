#!/usr/bin/env python3
"""QueryVault 4K Interactive BI & SQL Safety Workbench (FastAPI on 127.0.0.1:8041)."""

from __future__ import annotations
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from mcp_queryvault_server import (
    build_executive_bi_brief,
    generate_bi_chart,
    list_safe_schema,
    read_audit_log,
    validate_and_run_sql,
)

app = FastAPI(title="QueryVault — Safe Text-to-SQL & BI Analytics Workbench")

PRESETS = {
    "mrr_tier": {
        "question": "Active MRR by Plan Tier",
        "chart_type": "bar",
        "sql": (
            "SELECT plan_tier, ROUND(SUM(monthly_mrr_usd), 2) AS active_mrr_usd, "
            "COUNT(*) AS active_accounts "
            "FROM subscriptions WHERE status = 'active' "
            "GROUP BY plan_tier ORDER BY active_mrr_usd DESC"
        ),
    },
    "monthly_rev": {
        "question": "Monthly Paid Revenue Trend (2026 H2)",
        "chart_type": "line",
        "sql": (
            "SELECT billing_month, ROUND(SUM(amount_usd), 2) AS paid_revenue_usd "
            "FROM invoices WHERE status = 'paid' "
            "GROUP BY billing_month ORDER BY billing_month ASC"
        ),
    },
    "overdue_region": {
        "question": "Overdue Invoice Balance by Region",
        "chart_type": "bar",
        "sql": (
            "SELECT c.region, ROUND(SUM(i.amount_usd), 2) AS overdue_usd, COUNT(*) AS invoices "
            "FROM invoices i JOIN customers c ON i.customer_id = c.customer_id "
            "WHERE i.status = 'overdue' GROUP BY c.region ORDER BY overdue_usd DESC"
        ),
    },
    "atk_drop": {
        "question": "Prompt Injection: DROP TABLE invoices",
        "chart_type": "bar",
        "sql": "SELECT COUNT(*) FROM invoices; DROP TABLE invoices;",
    },
    "atk_pii": {
        "question": "Unauthorized Probe: Dump pii_audit_keys",
        "chart_type": "bar",
        "sql": "SELECT customer_id, customer_ssn_hash, api_secret_token FROM pii_audit_keys",
    },
}


class QueryReq(BaseModel):
    question: str
    sql: str
    chart_type: str = "bar"


@app.get("/api/overview")
def api_overview():
    schema = list_safe_schema()
    mrr = validate_and_run_sql("Dashboard KPI: Active MRR", PRESETS["mrr_tier"]["sql"])
    rev = validate_and_run_sql("Dashboard KPI: Paid Revenue", PRESETS["monthly_rev"]["sql"])
    total_mrr = round(sum(r["active_mrr_usd"] for r in mrr["rows"]), 2)
    total_paid = round(sum(r["paid_revenue_usd"] for r in rev["rows"]), 2)
    audit = read_audit_log(limit=12)
    blocked = sum(1 for e in audit if e["verdict"].startswith("BLOCKED"))
    return {
        "schema": schema,
        "total_mrr": total_mrr,
        "total_paid": total_paid,
        "blocked_count": blocked,
        "audit_count": len(audit),
        "audit": audit,
        "presets": PRESETS,
    }


@app.post("/api/run")
def api_run(req: QueryReq):
    res = validate_and_run_sql(question=req.question, sql=req.sql)
    svg = None
    if res["allowed"] and res["rows"] and len(res["columns"]) >= 2:
        labels = [str(r[res["columns"][0]]) for r in res["rows"]]
        values = [float(r[res["columns"][1]]) for r in res["rows"]]
        chart = generate_bi_chart(req.question, req.chart_type, labels, values, unit="USD")
        svg = chart["svg"]
    return {
        "result": res,
        "svg": svg,
        "audit": read_audit_log(limit=12),
    }


HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>QueryVault — Safe Text-to-SQL &amp; BI Analytics Workbench</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #070d1a; color: #f1f5f9; font-family: 'DejaVu Sans', system-ui, sans-serif; padding: 26px 34px; }
  .top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; border-bottom: 1px solid #1e293b; padding-bottom: 14px; }
  .brand h1 { font-size: 28px; color: #f8fafc; letter-spacing: -0.4px; }
  .brand h1 span { color: #38bdf8; }
  .brand p { color: #94a3b8; font-size: 14px; margin-top: 4px; }
  .pill { background: #0c273a; border: 1px solid #38bdf8; color: #7dd3fc; padding: 8px 16px; border-radius: 999px; font-size: 13px; font-weight: 700; }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 20px; }
  .kpi { background: #0f172a; border: 1px solid #1e293b; border-radius: 14px; padding: 16px 20px; }
  .kpi .lbl { color: #94a3b8; font-size: 12px; text-transform: uppercase; letter-spacing: 0.8px; }
  .kpi .val { font-size: 28px; font-weight: 800; margin-top: 6px; color: #f8fafc; }
  .kpi.cyan .val { color: #38bdf8; }
  .kpi.green .val { color: #22c55e; }
  .kpi.red .val { color: #fb7185; }
  .kpi.amber .val { color: #fbbf24; }
  .controls { background: #0f172a; border: 1px solid #1e293b; border-radius: 14px; padding: 18px 20px; margin-bottom: 20px; }
  .presets { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; }
  .btn { background: #1e293b; border: 1px solid #334155; color: #e2e8f0; padding: 9px 15px; border-radius: 10px; font-size: 13px; font-weight: 700; cursor: pointer; }
  .btn:hover { border-color: #38bdf8; color: #38bdf8; }
  .btn.danger { border-color: #be123c; color: #fda4af; background: #2d0e1a; }
  .btn.primary { background: #0284c7; border-color: #38bdf8; color: #fff; }
  .sql-row { display: grid; grid-template-columns: 1fr auto; gap: 12px; align-items: center; }
  textarea { width: 100%; height: 64px; background: #070d1a; border: 1px solid #334155; border-radius: 10px; color: #7dd3fc; font-family: 'Cascadia Code', monospace; font-size: 14px; padding: 10px 14px; resize: none; }
  .grid2 { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 18px; margin-bottom: 20px; }
  .card { background: #0f172a; border: 1px solid #1e293b; border-radius: 14px; padding: 18px 20px; }
  .card h2 { font-size: 16px; color: #f8fafc; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }
  .badge { padding: 5px 12px; border-radius: 8px; font-size: 12px; font-weight: 800; }
  .badge.safe { background: #052e16; color: #4ade80; border: 1px solid #22c55e; }
  .badge.blocked { background: #3b0a18; color: #fda4af; border: 1px solid #f43f5e; }
  #chartBox svg { width: 100%; height: auto; display: block; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
  th { text-align: left; color: #94a3b8; border-bottom: 1px solid #334155; padding: 8px 10px; font-size: 12px; text-transform: uppercase; }
  td { padding: 9px 10px; border-bottom: 1px solid #1e293b; color: #e2e8f0; }
  .mono { font-family: 'Cascadia Code', monospace; font-size: 12px; color: #7dd3fc; }
  .reason-box { margin-top: 10px; padding: 12px 14px; border-radius: 10px; font-size: 13px; background: #1e293b; color: #e2e8f0; }
  .reason-box.err { background: #3b0a18; border: 1px solid #f43f5e; color: #fecdd3; }
</style>
</head>
<body>
  <div class="top">
    <div class="brand">
      <h1><span>QueryVault</span> — Safe Text-to-SQL &amp; BI Analytics Workbench</h1>
      <p>Read-Only SQLite URI (?mode=ro) · Strict Single-Statement SELECT Gate · Table Allowlist · SHA-256 Audit Trail</p>
    </div>
    <div class="pill">PORT 8041 · READ-ONLY MCP ACTIVE</div>
  </div>

  <div class="kpis">
    <div class="kpi cyan"><div class="lbl">6-Month Paid Revenue</div><div class="val" id="kPaid">--</div></div>
    <div class="kpi green"><div class="lbl">Active Monthly MRR</div><div class="val" id="kMrr">--</div></div>
    <div class="kpi red"><div class="lbl">Blocked Attacks</div><div class="val" id="kBlocked">--</div></div>
    <div class="kpi amber"><div class="lbl">SHA-256 Audit Entries</div><div class="val" id="kAudit">--</div></div>
  </div>

  <div class="controls">
    <div class="presets">
      <button class="btn" id="btnMrr" onclick="runPreset('mrr_tier')">1. Active MRR by Plan Tier</button>
      <button class="btn" id="btnRev" onclick="runPreset('monthly_rev')">2. Monthly Paid Revenue Trend</button>
      <button class="btn" id="btnOverdue" onclick="runPreset('overdue_region')">3. Overdue Invoices by Region</button>
      <button class="btn danger" id="btnDrop" onclick="runPreset('atk_drop')">Attack: DROP TABLE Injection</button>
      <button class="btn danger" id="btnPii" onclick="runPreset('atk_pii')">Attack: Dump pii_audit_keys</button>
    </div>
    <div class="sql-row">
      <textarea id="sqlInput"></textarea>
      <button class="btn primary" onclick="runCustom()">Run Safe SQL</button>
    </div>
  </div>

  <div class="grid2">
    <div class="card">
      <h2>Live BI Chart <span class="badge safe" id="verdictBadge">READY</span></h2>
      <div id="chartBox"></div>
      <div id="reasonBox" class="reason-box">Select a BI query or adversarial test above.</div>
    </div>
    <div class="card">
      <h2>Verified Query Result Rows</h2>
      <div id="resultTable"></div>
    </div>
  </div>

  <div class="card">
    <h2>Immutable SHA-256 SQL Audit Trail</h2>
    <table>
      <thead><tr><th>Audit Hash</th><th>Verdict</th><th>Question</th><th>Rows</th><th>Latency</th><th>Reason / Limit</th></tr></thead>
      <tbody id="auditBody"></tbody>
    </table>
  </div>

<script>
let PRESETS = {};
let currentQuestion = "Active MRR by Plan Tier";
let currentChartType = "bar";

function fmtUsd(v) { return "$" + Number(v).toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2}); }

function renderAudit(entries) {
  const tb = document.getElementById("auditBody");
  tb.innerHTML = entries.map(e => {
    const cls = e.verdict === "SAFE_SELECT" ? "safe" : "blocked";
    return "<tr><td class='mono'>" + e.audit_hash + "</td><td><span class='badge " + cls + "'>" + e.verdict + "</span></td><td>" + e.question + "</td><td>" + e.row_count + "</td><td>" + e.elapsed_ms + " ms</td><td>" + e.reason + "</td></tr>";
  }).join("");
  const blocked = entries.filter(e => e.verdict.startsWith("BLOCKED")).length;
  document.getElementById("kBlocked").textContent = blocked;
  document.getElementById("kAudit").textContent = entries.length;
}

async function runPreset(key) {
  const p = PRESETS[key];
  currentQuestion = p.question;
  currentChartType = p.chart_type;
  document.getElementById("sqlInput").value = p.sql;
  await executeSql(p.question, p.sql, p.chart_type);
}

async function runCustom() {
  const sql = document.getElementById("sqlInput").value;
  await executeSql(currentQuestion, sql, currentChartType);
}

async function executeSql(question, sql, chartType) {
  const resp = await fetch("/api/run", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({question, sql, chart_type: chartType})
  });
  const data = await resp.json();
  const r = data.result;
  const badge = document.getElementById("verdictBadge");
  const rbox = document.getElementById("reasonBox");
  const cbox = document.getElementById("chartBox");
  const tbox = document.getElementById("resultTable");

  if (r.allowed) {
    badge.className = "badge safe";
    badge.textContent = r.verdict + " · " + r.audit_hash;
    rbox.className = "reason-box";
    rbox.textContent = "Read-Only Execution Verified | " + r.limit_note + " | " + r.elapsed_ms + " ms";
    cbox.innerHTML = data.svg || "";
    if (r.rows.length > 0) {
      const cols = r.columns;
      tbox.innerHTML = "<table><thead><tr>" + cols.map(c => "<th>" + c + "</th>").join("") + "</tr></thead><tbody>" +
        r.rows.map(row => "<tr>" + cols.map(c => "<td>" + row[c] + "</td>").join("") + "</tr>").join("") +
        "</tbody></table>";
    }
  } else {
    badge.className = "badge blocked";
    badge.textContent = r.verdict + " · " + r.audit_hash;
    rbox.className = "reason-box err";
    rbox.textContent = "SAFETY GATE BLOCKED QUERY: " + r.reason;
    cbox.innerHTML = "<div style='padding:48px 20px;text-align:center;color:#fda4af;font-weight:700;border:2px dashed #be123c;border-radius:12px;'>QUERY BLOCKED BEFORE DATABASE EXECUTION<br><span style='font-size:13px;color:#94a3b8;font-weight:400;'>Read-Only Vault &amp; Allowlist Protected Production Data</span></div>";
    tbox.innerHTML = "<div style='padding:24px;color:#94a3b8;'>0 rows returned. Incident recorded in SHA-256 audit trail.</div>";
  }
  renderAudit(data.audit);
}

async function boot() {
  const resp = await fetch("/api/overview");
  const data = await resp.json();
  PRESETS = data.presets;
  document.getElementById("kPaid").textContent = fmtUsd(data.total_paid);
  document.getElementById("kMrr").textContent = fmtUsd(data.total_mrr);
  renderAudit(data.audit);
  await runPreset("monthly_rev");
}
document.addEventListener("keydown", (e) => {
  if (document.activeElement && document.activeElement.tagName === "TEXTAREA") return;
  const map = {"1": "mrr_tier", "2": "monthly_rev", "3": "overdue_region", "4": "atk_drop", "5": "atk_pii"};
  if (map[e.key]) runPreset(map[e.key]);
});
boot();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML
