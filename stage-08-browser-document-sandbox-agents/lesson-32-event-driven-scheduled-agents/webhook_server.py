"""FastAPI HMAC-SHA256 Webhook Receiver + Event-Driven Agent Control Plane."""

from __future__ import annotations
import asyncio, hashlib, hmac, json, os, time
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from job_store import JobStore
from agent_worker import BackgroundWorker, CronScheduler

WEBHOOK_SECRET = os.environ.get("ECA_WEBHOOK_SECRET", "eca_live_webhook_secret_2026")
DB_PATH = Path(os.environ.get("ECA_DB_PATH", "event_agent.db"))


def sign_payload(body: bytes, secret: str = WEBHOOK_SECRET) -> str:
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(body: bytes, signature_header: str | None, secret: str = WEBHOOK_SECRET) -> bool:
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = sign_payload(body, secret)
    return hmac.compare_digest(expected, signature_header)


def create_app(db_path: str | Path = DB_PATH, start_background: bool = True) -> FastAPI:
    store = JobStore(db_path)
    worker = BackgroundWorker(store, worker_id="worker-alpha-1", poll_interval_s=0.2, base_backoff_s=0.5)
    scheduler = CronScheduler(store, tick_seconds=900.0)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        tasks = []
        if start_background:
            tasks.append(asyncio.create_task(worker.run_forever()))
            tasks.append(asyncio.create_task(scheduler.run_forever()))
        yield
        worker.stop()
        scheduler.stop()
        for t in tasks:
            t.cancel()

    app = FastAPI(title="EventPulse Agent Control Plane", lifespan=lifespan)
    app.state.store = store
    app.state.worker = worker
    app.state.scheduler = scheduler

    @app.post("/webhooks/events")
    async def receive_webhook(
        request: Request,
        x_hub_signature_256: str | None = Header(default=None),
        x_idempotency_key: str | None = Header(default=None),
    ):
        raw_body = await request.body()
        if not verify_signature(raw_body, x_hub_signature_256):
            raise HTTPException(status_code=401, detail="Invalid HMAC-SHA256 webhook signature")

        data = json.loads(raw_body.decode("utf-8"))
        event_type = data.get("event_type", "unknown.event")
        payload = data.get("payload", {})
        idem_key = x_idempotency_key or data.get("event_id") or hashlib.sha256(raw_body).hexdigest()[:16]

        job_id, created = store.enqueue_job(
            idempotency_key=idem_key,
            source="webhook",
            event_type=event_type,
            payload=payload,
            max_attempts=int(data.get("max_attempts", 3)),
        )
        if not created:
            return JSONResponse(
                status_code=200,
                content={"status": "deduplicated", "job_id": job_id, "idempotency_key": idem_key},
            )
        return JSONResponse(
            status_code=202,
            content={"status": "accepted", "job_id": job_id, "idempotency_key": idem_key},
        )

    @app.post("/api/demo/send-signed")
    async def demo_send_signed(payload: dict):
        body = json.dumps(payload).encode("utf-8")
        sig = sign_payload(body)
        idem = payload.get("idempotency_key", f"wh-{int(time.time()*1000)}")
        if not verify_signature(body, sig):
            raise HTTPException(status_code=401, detail="Signature mismatch")
        job_id, created = store.enqueue_job(
            idempotency_key=idem,
            source="webhook",
            event_type=payload.get("event_type", "stripe.payment_failed"),
            payload=payload.get("payload", {}),
            max_attempts=int(payload.get("max_attempts", 3)),
        )
        return {"status": "accepted" if created else "deduplicated", "job_id": job_id, "signature": sig[:24] + "..."}

    @app.post("/api/cron/{name}/trigger")
    async def trigger_cron(name: str):
        try:
            job_id, created = scheduler.trigger_schedule(name)
            return {"status": "triggered" if created else "deduplicated", "job_id": job_id, "schedule": name}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/jobs/{job_id}/replay")
    async def replay_dlq(job_id: int):
        ok = store.replay_dead_letter(job_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Job not found in dead-letter queue")
        return {"status": "requeued", "job_id": job_id}

    @app.get("/api/dashboard")
    async def dashboard_data():
        return store.get_snapshot()

    @app.get("/", response_class=HTMLResponse)
    async def index():
        return HTML_DASHBOARD

    return app


HTML_DASHBOARD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>EventPulse — Event-Driven Agent Control Plane</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #070d1a; color: #e2e8f0; font-family: 'Segoe UI', Inter, system-ui, sans-serif; padding: 28px 34px; }
  .topbar { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #1e293b; padding-bottom: 18px; margin-bottom: 22px; }
  .brand h1 { font-size: 30px; color: #f8fafc; letter-spacing: -0.4px; }
  .brand p { color: #94a3b8; font-size: 16px; margin-top: 4px; }
  .hb-pill { background: #064e3b; border: 1px solid #10b981; color: #a7f3d0; padding: 10px 18px; border-radius: 999px; font-weight: 700; font-size: 15px; }
  .kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: 16px; margin-bottom: 22px; }
  .kpi { background: #0f172a; border: 1px solid #1e293b; border-radius: 14px; padding: 18px 20px; }
  .kpi .lbl { color: #94a3b8; font-size: 14px; text-transform: uppercase; letter-spacing: 0.7px; }
  .kpi .val { font-size: 38px; font-weight: 800; margin-top: 6px; }
  .c-cyan { color: #38bdf8; } .c-green { color: #34d399; } .c-amber { color: #fbbf24; } .c-rose { color: #fb7185; } .c-violet { color: #c084fc; }
  .actions { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 22px; }
  button { cursor: pointer; border: none; border-radius: 10px; padding: 13px 20px; font-size: 16px; font-weight: 700; transition: transform .1s, opacity .15s; }
  button:hover { opacity: 0.92; transform: translateY(-1px); }
  .btn-blue { background: #2563eb; color: #fff; }
  .btn-violet { background: #7c3aed; color: #fff; }
  .btn-amber { background: #d97706; color: #fff; }
  .btn-rose { background: #e11d48; color: #fff; }
  .btn-emerald { background: #059669; color: #fff; }
  .toast { background: #1e293b; border-left: 4px solid #38bdf8; padding: 12px 18px; border-radius: 8px; margin-bottom: 18px; font-size: 16px; color: #e0f2fe; min-height: 46px; display: flex; align-items: center; }
  .grid { display: grid; grid-template-columns: 2.3fr 1fr; gap: 20px; }
  .panel { background: #0f172a; border: 1px solid #1e293b; border-radius: 14px; padding: 18px 20px; }
  .panel h2 { font-size: 19px; color: #f1f5f9; margin-bottom: 14px; }
  table { width: 100%; border-collapse: collapse; font-size: 15px; }
  th { text-align: left; color: #94a3b8; border-bottom: 1px solid #1e293b; padding: 10px 8px; font-weight: 600; }
  td { border-bottom: 1px solid #162033; padding: 11px 8px; vertical-align: top; }
  .pill { display: inline-block; padding: 4px 10px; border-radius: 999px; font-weight: 700; font-size: 13px; text-transform: uppercase; }
  .st-completed { background: #064e3b; color: #6ee7b7; }
  .st-retrying { background: #78350f; color: #fde68a; }
  .st-dead_letter { background: #881337; color: #fda4af; }
  .st-queued, .st-running { background: #1e3a8a; color: #93c5fd; }
  .mono { font-family: 'Cascadia Code', monospace; font-size: 13.5px; color: #cbd5e1; }
  .cron-card { background: #131f38; border: 1px solid #233554; border-radius: 10px; padding: 14px; margin-bottom: 12px; }
  .cron-card .cname { font-weight: 700; font-size: 16px; color: #e2e8f0; }
  .cron-card .cexpr { color: #38bdf8; font-family: monospace; font-size: 14px; margin-top: 4px; }
  .cron-card .cmeta { color: #94a3b8; font-size: 14px; margin-top: 6px; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>EventPulse — Event-Driven Agent Control Plane</h1>
      <p>Emmanuel Corels Academy · HMAC Webhooks · Idempotent SQLite Queue · Cron Triggers · Backoff &amp; DLQ</p>
    </div>
    <div class="hb-pill" id="worker-pill">WORKER: CONNECTING...</div>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Total Jobs</div><div class="val c-cyan" id="k-total">0</div></div>
    <div class="kpi"><div class="lbl">Completed</div><div class="val c-green" id="k-completed">0</div></div>
    <div class="kpi"><div class="lbl">Retrying</div><div class="val c-amber" id="k-retrying">0</div></div>
    <div class="kpi"><div class="lbl">Dead-Letter Queue</div><div class="val c-rose" id="k-dlq">0</div></div>
    <div class="kpi"><div class="lbl">Processed Count</div><div class="val c-violet" id="k-proc">0</div></div>
  </div>

  <div class="actions">
    <button id="btn-stripe" class="btn-blue" onclick="sendStripeWebhook()">1. Send Signed Stripe Webhook</button>
    <button id="btn-cron" class="btn-violet" onclick="triggerCron()">2. Trigger Cron Digest</button>
    <button id="btn-fail" class="btn-rose" onclick="injectFailing()">3. Inject Failing Event (DLQ)</button>
    <button id="btn-replay" class="btn-emerald" onclick="replayLatestDlq()">4. Replay Latest DLQ Job</button>
  </div>

  <div class="toast" id="toast">Ready — awaiting signed webhooks or scheduled cron triggers.</div>

  <div class="grid">
    <div class="panel">
      <h2>Live Durable Job Queue &amp; Agent Execution Log</h2>
      <table>
        <thead>
          <tr><th>ID</th><th>Source</th><th>Event Type</th><th>Idempotency Key</th><th>Attempts</th><th>Status</th><th>Agent Outcome / Error</th></tr>
        </thead>
        <tbody id="jobs-body"></tbody>
      </table>
    </div>
    <div class="panel">
      <h2>Cron Schedules &amp; Worker Heartbeats</h2>
      <div id="crons-box"></div>
      <div id="workers-box" style="margin-top:16px;"></div>
    </div>
  </div>

<script>
let lastDlqId = null;
function setToast(msg) { document.getElementById('toast').textContent = msg; }

async function sendStripeWebhook() {
  const r = await fetch('/api/demo/send-signed', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      event_type: 'stripe.payment_failed',
      idempotency_key: 'evt_stripe_inv_9042',
      payload: { customer: 'cust_acmecorp_88', amount_usd: 299, decline_code: 'expired_card' }
    })
  });
  const d = await r.json();
  setToast('HMAC-SHA256 verified (' + d.signature + ') -> Job #' + d.job_id + ' [' + d.status.toUpperCase() + ']');
  refresh();
}

async function triggerCron() {
  const r = await fetch('/api/cron/daily_health_digest/trigger', { method: 'POST' });
  const d = await r.json();
  setToast('Cron schedule daily_health_digest fired -> Job #' + d.job_id + ' [' + d.status.toUpperCase() + ']');
  refresh();
}

async function injectFailing() {
  const r = await fetch('/api/demo/send-signed', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      event_type: 'billing.invoice_sync',
      idempotency_key: 'evt_fail_sync_' + Date.now(),
      max_attempts: 3,
      payload: { invoice_id: 'INV-7741', simulate_failure: true }
    })
  });
  const d = await r.json();
  setToast('Injected failing event -> Job #' + d.job_id + ' will retry with exponential backoff then enter DLQ.');
  refresh();
}

async function replayLatestDlq() {
  if (!lastDlqId) { setToast('No job currently in Dead-Letter Queue.'); return; }
  const r = await fetch('/api/jobs/' + lastDlqId + '/replay', { method: 'POST' });
  const d = await r.json();
  setToast('Replayed DLQ Job #' + d.job_id + ' with patched payload -> status: ' + d.status.toUpperCase());
  refresh();
}

async function refresh() {
  const res = await fetch('/api/dashboard');
  const data = await res.json();
  document.getElementById('k-total').textContent = data.counts.total;
  document.getElementById('k-completed').textContent = data.counts.completed;
  document.getElementById('k-retrying').textContent = data.counts.retrying;
  document.getElementById('k-dlq').textContent = data.counts.dead_letter;

  const w = data.workers[0];
  if (w) {
    document.getElementById('k-proc').textContent = w.processed_count;
    document.getElementById('worker-pill').textContent = 'WORKER ' + w.worker_id + ' · ALIVE (' + w.status + ')';
  }

  lastDlqId = null;
  const tbody = document.getElementById('jobs-body');
  tbody.innerHTML = data.jobs.map(j => {
    if (j.status === 'dead_letter' && !lastDlqId) lastDlqId = j.id;
    let outcome = j.last_error || '';
    if (j.result_json) {
      try { outcome = JSON.parse(j.result_json).summary || j.result_json; } catch {}
    }
    return '<tr>' +
      '<td class="mono">#' + j.id + '</td>' +
      '<td>' + j.source + '</td>' +
      '<td class="mono">' + j.event_type + '</td>' +
      '<td class="mono">' + j.idempotency_key + '</td>' +
      '<td class="mono">' + j.attempts + '/' + j.max_attempts + '</td>' +
      '<td><span class="pill st-' + j.status + '">' + j.status + '</span></td>' +
      '<td>' + outcome + '</td>' +
      '</tr>';
  }).join('');

  document.getElementById('crons-box').innerHTML = data.crons.map(c =>
    '<div class="cron-card">' +
      '<div class="cname">' + c.name + '</div>' +
      '<div class="cexpr">' + c.cron_expr + ' -> ' + c.event_type + '</div>' +
      '<div class="cmeta">Runs triggered: <strong>' + c.run_count + '</strong></div>' +
    '</div>'
  ).join('');

  document.getElementById('workers-box').innerHTML = data.workers.map(wk =>
    '<div class="cron-card">' +
      '<div class="cname">Heartbeat: ' + wk.worker_id + '</div>' +
      '<div class="cmeta">State: <strong>' + wk.status + '</strong> · Processed: <strong>' + wk.processed_count + '</strong></div>' +
    '</div>'
  ).join('');
}
refresh();
setInterval(refresh, 500);
</script>
</body>
</html>
"""

app = create_app()
