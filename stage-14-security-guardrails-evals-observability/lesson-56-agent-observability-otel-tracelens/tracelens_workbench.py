#!/usr/bin/env python3
"""TraceLens — Live FastAPI MCP Observability Workbench (Port 8056)."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import uvicorn

from tracelens_agent import (
    TRACE_STORE,
    analyze_cost_and_latency,
    export_slo_audit_report,
    replay_incident_trace,
    seed_default_traces,
)

app = FastAPI(title="TraceLens MCP Observability Workbench", version="1.0.0")
seed_default_traces()


class AuditRequest(BaseModel):
    trace_id: str
    run_key: str
    operator: str = "oncall-sre"


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "tracelens-workbench", "port": 8056, "traces": len(TRACE_STORE)}


@app.get("/api/traces")
def list_traces() -> dict:
    seed_default_traces()
    items = []
    for tid, rec in TRACE_STORE.items():
        an = analyze_cost_and_latency(tid)
        items.append({
            "trace_id": tid,
            "service_name": rec["service_name"],
            "span_count": rec["span_count"],
            "total_tokens": rec["total_tokens"],
            "total_cost_usd": an["total_cost_usd"],
            "p99_latency_ms": an["p99_latency_ms"],
            "slo_status": an["slo_status"],
            "pii_redacted_fields": rec["pii_redacted_fields"],
        })
    return {"traces": items}


@app.get("/api/trace/{trace_id}")
def get_trace_detail(trace_id: str) -> dict:
    seed_default_traces()
    rec = TRACE_STORE.get(trace_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Trace not found: {trace_id}")
    analysis = analyze_cost_and_latency(trace_id)
    replay = replay_incident_trace(trace_id, "tr-baseline-healthy-001")
    return {"trace": rec, "analysis": analysis, "replay": replay}


@app.post("/api/audit")
def create_audit(req: AuditRequest) -> dict:
    seed_default_traces()
    try:
        return export_slo_audit_report(req.trace_id, req.run_key, req.operator)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>TraceLens — Production Agent Observability Workbench</title>
<style>
  :root {
    --bg: #0b1120; --panel: #111827; --card: #162033; --border: #26354d;
    --text: #f8fafc; --muted: #94a3b8; --amber: #f59e0b; --emerald: #10b981;
    --rose: #f43f5e; --sky: #38bdf8; --violet: #a78bfa;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: Inter, "DejaVu Sans", system-ui, sans-serif; background: var(--bg); color: var(--text); padding: 24px 32px; }
  .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 20px; }
  .brand h1 { font-size: 28px; font-weight: 800; letter-spacing: -0.4px; }
  .brand h1 span { color: var(--amber); }
  .brand p { color: var(--muted); font-size: 14px; margin-top: 4px; }
  .controls { display: flex; gap: 10px; }
  button { border: 1px solid var(--border); background: var(--card); color: var(--text); padding: 10px 16px; border-radius: 8px; font-weight: 700; font-size: 14px; cursor: pointer; }
  button:hover { border-color: var(--amber); }
  button.btn-incident { background: #3b1322; border-color: var(--rose); color: #fecdd3; }
  button.btn-healthy { background: #0c2e24; border-color: var(--emerald); color: #a7f3d0; }
  button.btn-audit { background: #38250a; border-color: var(--amber); color: #fde68a; }
  .kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 20px; }
  .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }
  .kpi .label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.6px; }
  .kpi .val { font-size: 26px; font-weight: 800; margin-top: 6px; }
  .kpi .sub { font-size: 12px; color: var(--muted); margin-top: 4px; }
  .status-breached { color: var(--rose); }
  .status-healthy { color: var(--emerald); }
  .main-grid { display: grid; grid-template-columns: 1.55fr 1fr; gap: 18px; }
  .panel { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 18px; }
  .panel h2 { font-size: 17px; font-weight: 800; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }
  .badge { font-size: 12px; padding: 3px 10px; border-radius: 999px; font-weight: 700; }
  .badge-rose { background: rgba(244,63,94,0.18); color: #fda4af; border: 1px solid rgba(244,63,94,0.5); }
  .badge-emerald { background: rgba(16,185,129,0.18); color: #6ee7b7; border: 1px solid rgba(16,185,129,0.5); }
  .badge-amber { background: rgba(245,158,11,0.18); color: #fcd34d; border: 1px solid rgba(245,158,11,0.5); }
  .span-row { display: grid; grid-template-columns: 230px 1fr 90px 85px; gap: 10px; align-items: center; padding: 7px 8px; border-bottom: 1px solid #1e293b; font-size: 13px; }
  .span-name { font-family: "DejaVu Sans Mono", monospace; font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .bar-track { background: #0f172a; height: 18px; border-radius: 4px; position: relative; overflow: hidden; }
  .bar-fill { position: absolute; top: 2px; bottom: 2px; border-radius: 3px; min-width: 6px; }
  .bar-ok { background: linear-gradient(90deg, #10b981, #38bdf8); }
  .bar-err { background: linear-gradient(90deg, #f43f5e, #f59e0b); }
  .mono { font-family: "DejaVu Sans Mono", monospace; font-size: 12.5px; text-align: right; color: #cbd5e1; }
  .anomaly { background: rgba(244,63,94,0.10); border-left: 4px solid var(--rose); padding: 10px 12px; border-radius: 6px; margin-bottom: 10px; font-size: 13px; }
  .anomaly strong { color: #fda4af; display: block; margin-bottom: 3px; }
  .diff-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 12px; }
  .diff-box { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }
  .diff-box .k { font-size: 11.5px; color: var(--muted); }
  .diff-box .v { font-size: 18px; font-weight: 800; color: var(--amber); margin-top: 2px; }
  .remediation { background: #0f291e; border: 1px solid #059669; color: #d1fae5; padding: 12px; border-radius: 8px; font-size: 13px; line-height: 1.45; margin-bottom: 12px; }
  .receipt { background: #1e1b2e; border: 1px solid #7c3aed; color: #e9d5ff; padding: 12px; border-radius: 8px; font-family: "DejaVu Sans Mono", monospace; font-size: 12px; line-height: 1.5; }
</style>
</head>
<body>
<div class="header">
  <div class="brand">
    <h1>Trace<span>Lens</span> MCP Observability Workbench</h1>
    <p>OpenTelemetry Span Waterfall &bull; Token/USD Cost Telemetry &bull; Deterministic Incident Replay (Port 8056)</p>
  </div>
  <div class="controls">
    <button id="btn-incident" class="btn-incident" onclick="loadTrace('tr-incident-3am-412')">Load 3 AM Incident Trace</button>
    <button id="btn-healthy" class="btn-healthy" onclick="loadTrace('tr-baseline-healthy-001')">Load Healthy Baseline</button>
    <button id="btn-audit" class="btn-audit" onclick="exportReceipt()">Export SHA-256 SLO Receipt</button>
  </div>
</div>
<div class="kpis">
  <div class="kpi"><div class="label">SLO Verdict</div><div id="kpi-slo" class="val">--</div><div id="kpi-trace" class="sub">trace_id</div></div>
  <div class="kpi"><div class="label">Total Tokens</div><div id="kpi-tokens" class="val">--</div><div id="kpi-spans" class="sub">spans</div></div>
  <div class="kpi"><div class="label">Trace / Batch Cost</div><div id="kpi-cost" class="val">--</div><div id="kpi-batch" class="sub">projected</div></div>
  <div class="kpi"><div class="label">P99 Latency</div><div id="kpi-p99" class="val">--</div><div id="kpi-p50" class="sub">P50 / P95</div></div>
  <div class="kpi"><div class="label">PII Redacted</div><div id="kpi-pii" class="val" style="color:var(--sky)">--</div><div id="kpi-retries" class="sub">max tool retries</div></div>
</div>
<div class="main-grid">
  <div class="panel">
    <h2>OpenTelemetry Span Waterfall <span id="wf-badge" class="badge badge-amber">W3C Trace Context</span></h2>
    <div id="waterfall"></div>
  </div>
  <div class="panel">
    <h2>Anomalies &amp; Incident Replay Diff <span id="anom-badge" class="badge badge-rose">0 Anomalies</span></h2>
    <div id="anomalies"></div>
    <div class="diff-grid">
      <div class="diff-box"><div class="k">Token Explosion vs Baseline</div><div id="diff-tok" class="v">--</div></div>
      <div class="diff-box"><div class="k">Cost Multiplier vs Baseline</div><div id="diff-cost" class="v">--</div></div>
      <div class="diff-box"><div class="k">P99 Latency Multiplier</div><div id="diff-lat" class="v">--</div></div>
      <div class="diff-box"><div class="k">Root Cause Span</div><div id="diff-root" class="v" style="font-size:14px">--</div></div>
    </div>
    <div id="remediation" class="remediation">Select a trace to inspect deterministic root-cause replay.</div>
    <div id="receipt" class="receipt">Click "Export SHA-256 SLO Receipt" to seal an idempotent audit record.</div>
  </div>
</div>
<script>
let currentTraceId = "tr-incident-3am-412";
async function loadTrace(traceId) {
  currentTraceId = traceId;
  const res = await fetch("/api/trace/" + traceId);
  const data = await res.json();
  const t = data.trace, a = data.analysis, r = data.replay;
  const sloEl = document.getElementById("kpi-slo");
  sloEl.textContent = a.slo_status;
  sloEl.className = "val " + (a.slo_status === "BREACHED" ? "status-breached" : "status-healthy");
  document.getElementById("kpi-trace").textContent = t.trace_id;
  document.getElementById("kpi-tokens").textContent = t.total_tokens.toLocaleString();
  document.getElementById("kpi-spans").textContent = t.span_count + " spans (" + t.error_span_count + " errors)";
  document.getElementById("kpi-cost").textContent = "$" + a.total_cost_usd.toFixed(4);
  document.getElementById("kpi-batch").textContent = "$" + a.projected_batch_cost_usd.toFixed(2) + " / 1,729 calls";
  document.getElementById("kpi-p99").textContent = Math.round(a.p99_latency_ms).toLocaleString() + " ms";
  document.getElementById("kpi-p50").textContent = "P50 " + Math.round(a.p50_latency_ms) + "ms | P95 " + Math.round(a.p95_latency_ms) + "ms";
  document.getElementById("kpi-pii").textContent = t.pii_redacted_fields + " fields";
  document.getElementById("kpi-retries").textContent = "Max retries: " + a.max_tool_retries;
  const totalMs = Math.max(t.root_duration_ms, 1);
  const wf = document.getElementById("waterfall");
  wf.innerHTML = t.spans.map(sp => {
    const left = Math.min(96, (sp.start_ms / totalMs) * 100);
    const width = Math.max(2, Math.min(100 - left, (sp.duration_ms / totalMs) * 100));
    const cls = sp.status === "ERROR" ? "bar-err" : "bar-ok";
    const prefix = sp.parent_span_id ? "&nbsp;&nbsp;&#9492; " : "";
    return `<div class="span-row"><div class="span-name">${prefix}${sp.name}</div><div class="bar-track"><div class="bar-fill ${cls}" style="left:${left.toFixed(1)}%;width:${width.toFixed(1)}%"></div></div><div class="mono">${sp.duration_ms} ms</div><div class="mono">$${sp.cost_usd.toFixed(4)}</div></div>`;
  }).join("");
  const ab = document.getElementById("anom-badge");
  ab.textContent = a.anomaly_count + (a.anomaly_count === 1 ? " Anomaly" : " Anomalies");
  ab.className = "badge " + (a.anomaly_count > 0 ? "badge-rose" : "badge-emerald");
  document.getElementById("anomalies").innerHTML = a.anomalies.length
    ? a.anomalies.map(x => `<div class="anomaly"><strong>[${x.severity}] ${x.type}</strong>${x.detail}</div>`).join("")
    : `<div class="remediation">All OpenTelemetry spans are within latency and token-cost SLO budgets.</div>`;
  document.getElementById("diff-tok").textContent = r.token_multiplier + "x (" + (r.token_delta >= 0 ? "+" : "") + r.token_delta.toLocaleString() + ")";
  document.getElementById("diff-cost").textContent = r.cost_multiplier + "x";
  document.getElementById("diff-lat").textContent = r.latency_multiplier + "x";
  document.getElementById("diff-root").textContent = r.root_cause_span;
  document.getElementById("remediation").textContent = "Remediation: " + r.remediation;
}
async function exportReceipt() {
  const res = await fetch("/api/audit", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({trace_id: currentTraceId, run_key: "wb-" + currentTraceId})
  });
  const rec = await res.json();
  document.getElementById("receipt").innerHTML =
    `Receipt: <strong>${rec.receipt_id}</strong> | SLO: <strong>${rec.slo_status}</strong> | Replay: ${rec.idempotent_replay}<br/>` +
    `SHA-256: ${rec.chain_hash}`;
}
loadTrace("tr-incident-3am-412");
</script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML_PAGE


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8056, log_level="warning")
