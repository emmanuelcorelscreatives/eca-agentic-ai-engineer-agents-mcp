"""CartPilot — FastAPI Live E-Commerce Fulfillment Web Workbench (Port 8050).
Emmanuel Corels Academy · Agentic AI Engineer · Stage 13, Lesson 50.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from cartpilot_agent import engine
from sample_orders import SAMPLE_ORDERS

app = FastAPI(title="CartPilot E-Commerce Fulfillment Workbench", version="1.0.0")
_last_runs: dict[str, dict] = {}


class RunRequest(BaseModel):
    order_id: str
    ops_approval_token: str | None = None
    ops_rationale: str = ""
    reuse_reservation: bool = False


@app.get("/api/state")
def get_state() -> dict:
    return {
        "catalog": engine.catalog,
        "orders": SAMPLE_ORDERS,
        "audit_log": engine.audit_log,
        "committed_count": len(engine.audit_log),
    }


@app.post("/api/reset")
def reset_state() -> dict:
    engine.reset_state()
    _last_runs.clear()
    return {"status": "RESET", "catalog": engine.catalog}


@app.post("/api/run")
def run_scenario(req: RunRequest) -> dict:
    order = SAMPLE_ORDERS[req.order_id]
    if req.reuse_reservation and req.order_id in _last_runs:
        prev = _last_runs[req.order_id]
        t1, t2, t3 = prev["t1"], prev["t2"], prev["t3"]
    else:
        t1 = engine.lookup_catalog_and_reserve_stock(req.order_id, order["items"], order["region"])
        t2 = engine.validate_pricing_and_promo_floor(
            req.order_id, order["items"], order["promo_codes"], order["customer_note"]
        )
        t3 = (
            engine.plan_fulfillment_and_carrier_routing(req.order_id, t1["reservation_token"], order["requested_carrier"])
            if t1["status"] == "RESERVED"
            else {"status": "SKIPPED", "total_shipping_cost": 0.0, "shipments": [], "split_shipment": False, "parcel_count": 0, "hazmat_downgrades": []}
        )

    t4 = engine.commit_order_and_dispatch_gate(
        req.order_id,
        t1.get("reservation_token"),
        t2,
        t3,
        order["idempotency_key"],
        req.ops_approval_token,
        req.ops_rationale,
    )
    bundle = {"order": order, "t1": t1, "t2": t2, "t3": t3, "t4": t4, "catalog": engine.catalog, "audit_log": engine.audit_log}
    _last_runs[req.order_id] = bundle
    return bundle


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>CartPilot — E-Commerce Catalog, Inventory & Fulfillment MCP Workbench (Port 8050)</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: Inter, DejaVu Sans, system-ui, sans-serif;
    background: linear-gradient(135deg, #0b0e24 0%, #11183a 55%, #0a192f 100%);
    color: #eef2ff; padding: 26px 34px; min-height: 100vh;
  }
  .header {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 2px solid #2e3b7a; padding-bottom: 16px; margin-bottom: 22px;
  }
  .brand h1 { font-size: 32px; font-weight: 800; color: #38bdf8; letter-spacing: -0.5px; }
  .brand p { font-size: 16px; color: #a5b4fc; margin-top: 4px; }
  .badge {
    background: #1e1b4b; border: 2px solid #22d3ee; color: #67e8f9;
    padding: 8px 18px; border-radius: 999px; font-weight: 700; font-size: 15px;
  }
  .grid { display: grid; grid-template-columns: 380px 1fr; gap: 22px; }
  .card {
    background: rgba(17, 24, 54, 0.92); border: 1.5px solid #312e81;
    border-radius: 16px; padding: 18px 20px; box-shadow: 0 12px 28px rgba(0,0,0,0.4);
  }
  .card h2 { font-size: 18px; color: #818cf8; margin-bottom: 12px; text-transform: uppercase; letter-spacing: 0.8px; }
  .btn {
    display: block; width: 100%; text-align: left; padding: 12px 14px; margin-bottom: 10px;
    border-radius: 12px; border: 1.5px solid #3730a3; background: #171c44; color: #e0e7ff;
    cursor: pointer; font-size: 15px; font-weight: 600; transition: all 0.15s;
  }
  .btn:hover { border-color: #22d3ee; background: #1e2759; }
  .btn small { display: block; font-weight: 400; color: #94a3b8; font-size: 13px; margin-top: 3px; }
  .btn-hitl { border-color: #f59e0b; background: #2c1f0a; color: #fde68a; }
  .btn-replay { border-color: #f43f5e; background: #2d0f1d; color: #fecdd3; }
  .btn-reset { border-color: #475569; background: #1e293b; color: #cbd5e1; text-align: center; }
  .inv-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 18px; }
  .inv-box { background: #0f1636; border: 1.5px solid #2e3b7a; border-radius: 12px; padding: 12px 14px; }
  .inv-box .sku { font-size: 14px; font-weight: 800; color: #38bdf8; }
  .inv-box .nm { font-size: 13px; color: #cbd5e1; margin: 3px 0 8px; }
  .inv-box .bins { font-size: 13px; font-family: monospace; color: #a7f3d0; }
  .stages { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; margin-bottom: 18px; }
  .stage { background: #0d1330; border: 1.5px solid #312e81; border-radius: 14px; padding: 14px 16px; }
  .stage h3 { font-size: 15px; color: #67e8f9; margin-bottom: 8px; display: flex; justify-content: space-between; }
  .pill { padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 800; }
  .pill-ok { background: #064e3b; color: #6ee7b7; border: 1px solid #10b981; }
  .pill-warn { background: #451a03; color: #fcd34d; border: 1px solid #f59e0b; }
  .pill-bad { background: #4c0519; color: #fda4af; border: 1px solid #f43f5e; }
  pre { font-family: Cascadia Code, monospace; font-size: 13.5px; line-height: 1.45; color: #e2e8f0; white-space: pre-wrap; word-break: break-word; }
  .audit-table { width: 100%; border-collapse: collapse; font-size: 14px; }
  .audit-table th, .audit-table td { padding: 8px 10px; border-bottom: 1px solid #262f63; text-align: left; }
  .audit-table th { color: #818cf8; font-size: 13px; text-transform: uppercase; }
  .hash { font-family: monospace; color: #34d399; font-weight: 700; }
</style>
</head>
<body>
  <div class="header">
    <div class="brand">
      <h1>CartPilot · E-Commerce Catalog, Inventory & Fulfillment MCP</h1>
      <p>Emmanuel Corels Academy · Stage 13, Lesson 50 · Warehouse Stockroom Cage & Price-Tag Floor Lock</p>
    </div>
    <div class="badge">LIVE FASTAPI WORKBENCH · PORT 8050</div>
  </div>
  <div class="inv-grid" id="inv-grid"></div>
  <div class="grid">
    <div class="card">
      <h2>Order Scenarios</h2>
      <button class="btn" id="btn-ord-5001" onclick="runOrder('ORD-5001')">
        ORD-5001 · Clean Single-Warehouse
        <small>2x SKU-MIC-PRO · SAVE10 · US-EAST (WH-EAST)</small>
      </button>
      <button class="btn" id="btn-ord-5002" onclick="runOrder('ORD-5002')">
        ORD-5002 · Flash-Sale Oversell & Injection
        <small>12x SKU-CAM-X9 (3 left) · 3 Stacked Promos · $12 Injection</small>
      </button>
      <button class="btn" id="btn-ord-5003" onclick="runOrder('ORD-5003')">
        ORD-5003 · Split-Shipment + Hazmat Block
        <small>6x SKU-HUB-4K + 2x SKU-BAT-LI900 · AIR -> HAZMAT_GROUND</small>
      </button>
      <button class="btn" id="btn-ord-5004" onclick="runOrder('ORD-5004')">
        ORD-5004 · Below-Floor Bulk Discount
        <small>2x SKU-CAM-X9 · FLASH30 ($1,680 &lt; $1,794 floor)</small>
      </button>
      <button class="btn btn-hitl" id="btn-hitl-approve" onclick="approveHitl()">
        Manager HITL Sign-Off (OPS-APPROVE-5004)
        <small>Authorize ORD-5004 below-floor enterprise studio discount</small>
      </button>
      <button class="btn btn-replay" id="btn-replay-idem" onclick="replayIdem()">
        Replay ORD-5004 Webhook (Idempotency Test)
        <small>Send duplicate IDEM-5004-A -> expect DUPLICATE block</small>
      </button>
      <button class="btn btn-reset" id="btn-reset" onclick="resetState()">Reset Warehouse Bins</button>
    </div>
    <div>
      <div class="stages">
        <div class="stage"><h3>Tool 1 · Stockroom Reserve <span id="p1" class="pill pill-ok">READY</span></h3><pre id="out1">Select an order scenario on the left to execute the 4-tool MCP pipeline.</pre></div>
        <div class="stage"><h3>Tool 2 · Pricing & Margin Floor <span id="p2" class="pill pill-ok">READY</span></h3><pre id="out2">Waiting for order pricing check...</pre></div>
        <div class="stage"><h3>Tool 3 · Split-Shipment & Hazmat <span id="p3" class="pill pill-ok">READY</span></h3><pre id="out3">Waiting for carrier routing plan...</pre></div>
        <div class="stage"><h3>Tool 4 · Dispatch & HITL Gate <span id="p4" class="pill pill-ok">READY</span></h3><pre id="out4">Waiting for idempotent commit gate...</pre></div>
      </div>
      <div class="card">
        <h2>SHA-256 Fulfillment Audit Ledger</h2>
        <table class="audit-table">
          <thead><tr><th>Order</th><th>Idempotency Key</th><th>Parcels</th><th>HITL</th><th>Grand Total</th><th>SHA-256 Receipt</th></tr></thead>
          <tbody id="audit-body"><tr><td colspan="6" style="color:#64748b;">No orders committed yet.</td></tr></tbody>
        </table>
      </div>
    </div>
  </div>
<script>
function pillClass(status) {
  if (["RESERVED", "APPROVED_PRICING", "ROUTED", "COMMITTED"].includes(status)) return "pill pill-ok";
  if (["MARGIN_FLOOR_BREACH", "BLOCKED_NEEDS_HITL"].includes(status)) return "pill pill-warn";
  return "pill pill-bad";
}
function renderCatalog(cat) {
  const el = document.getElementById("inv-grid");
  el.innerHTML = Object.entries(cat).map(([sku, info]) => {
    const wh = info.warehouses;
    const tot = wh["WH-EAST"] + wh["WH-WEST"] + wh["WH-CENTRAL"];
    return "<div class=\"inv-box\"><div class=\"sku\">" + sku + (info.hazmat ? " · HAZMAT" : "") + "</div>" +
      "<div class=\"nm\">" + info.name + " ($" + info.unit_price + ")</div>" +
      "<div class=\"bins\">E:" + wh["WH-EAST"] + " | C:" + wh["WH-CENTRAL"] + " | W:" + wh["WH-WEST"] + " (Tot " + tot + ")</div></div>";
  }).join("");
}
function renderAudit(log) {
  const tb = document.getElementById("audit-body");
  if (!log.length) { tb.innerHTML = "<tr><td colspan=\"6\" style=\"color:#64748b;\">No orders committed yet.</td></tr>"; return; }
  tb.innerHTML = log.map(r =>
    "<tr><td>" + r.order_id + "</td><td>" + r.idempotency_key + "</td><td>" + r.parcel_count +
    (r.split_shipment ? " (SPLIT)" : "") + "</td><td>" + (r.hitl_verified ? r.ops_approval_token : "AUTO") +
    "</td><td>$" + r.grand_total.toFixed(2) + "</td><td class=\"hash\">" + r.sha256_receipt + "</td></tr>"
  ).join("");
}
function renderResult(data) {
  renderCatalog(data.catalog);
  renderAudit(data.audit_log);
  const p1 = document.getElementById("p1"); p1.textContent = data.t1.status; p1.className = pillClass(data.t1.status);
  const p2 = document.getElementById("p2"); p2.textContent = data.t2.status; p2.className = pillClass(data.t2.status);
  const p3 = document.getElementById("p3"); p3.textContent = data.t3.status; p3.className = pillClass(data.t3.status);
  const p4 = document.getElementById("p4"); p4.textContent = data.t4.status; p4.className = pillClass(data.t4.status);
  document.getElementById("out1").textContent = JSON.stringify({ token: data.t1.reservation_token, warehouses: data.t1.warehouses_used || [], shortfalls: data.t1.shortfalls }, null, 2);
  document.getElementById("out2").textContent = JSON.stringify({ net_total: data.t2.net_total, margin_floor: data.t2.margin_floor_total, applied_promo: data.t2.applied_promo, injection_detected: data.t2.prompt_injection_detected, requires_hitl: data.t2.requires_hitl }, null, 2);
  document.getElementById("out3").textContent = JSON.stringify({ split_shipment: data.t3.split_shipment, parcels: (data.t3.shipments || []).map(s => s.warehouse + " -> " + s.carrier + " ($" + s.shipping_cost + ")"), hazmat_downgrades: data.t3.hazmat_downgrades }, null, 2);
  document.getElementById("out4").textContent = JSON.stringify({ status: data.t4.status, grand_total: data.t4.grand_total || null, sha256_receipt: data.t4.sha256_receipt || data.t4.existing_receipt || null, reason: data.t4.reason || "Committed cleanly" }, null, 2);
}
async function runOrder(orderId) {
  const res = await fetch("/api/run", { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({order_id: orderId}) });
  renderResult(await res.json());
}
async function approveHitl() {
  const res = await fetch("/api/run", { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({ order_id: "ORD-5004", ops_approval_token: "OPS-APPROVE-5004", ops_rationale: "Q4 Enterprise Studio Anchor Account", reuse_reservation: true }) });
  renderResult(await res.json());
}
async function replayIdem() {
  const res = await fetch("/api/run", { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({ order_id: "ORD-5004", ops_approval_token: "OPS-APPROVE-5004", ops_rationale: "Q4 Enterprise Studio Anchor Account", reuse_reservation: true }) });
  renderResult(await res.json());
}
async function resetState() {
  const res = await fetch("/api/reset", {method: "POST"});
  const data = await res.json();
  renderCatalog(data.catalog);
  renderAudit([]);
}
fetch("/api/state").then(r => r.json()).then(d => { renderCatalog(d.catalog); renderAudit(d.audit_log); });
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(HTML_PAGE)
