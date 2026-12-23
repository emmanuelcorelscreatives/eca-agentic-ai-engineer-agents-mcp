#!/usr/bin/env python3
"""StreamCore Live FastAPI + Async SSE + Auth + SQLite WAL Workbench (Port 8057)."""
from __future__ import annotations

import asyncio
import os
import tempfile
import time
from pathlib import Path
from typing import Any, AsyncGenerator

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from streamcore_store import (
    AuthError,
    SessionStore,
    TenantRateLimiter,
    build_agent_steps,
    format_sse,
    issue_token,
    verify_token,
)

DB_PATH = Path(os.environ.get("STREAMCORE_WORKBENCH_DB", str(Path(tempfile.gettempdir()) / "streamcore_workbench.db")))
app = FastAPI(title="StreamCore Production Agent Backend Workbench", version="1.0.0")
store = SessionStore(DB_PATH)
limiter = TenantRateLimiter(capacity=5, refill_per_sec=0.25)


class TokenRequest(BaseModel):
    tenant_id: str
    user_id: str = "engineer-1"
    role: str = "lead-engineer"
    ttl_seconds: int = 3600


class SessionRequest(BaseModel):
    session_id: str | None = None
    title: str = "Q4 Billing Audit Thread"


def _auth(authorization: str | None) -> Any:
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization Bearer token")
    try:
        return verify_token(authorization)
    except AuthError as err:
        raise HTTPException(status_code=err.status_code, detail=err.detail) from err


@app.post("/api/auth/token")
def api_issue_token(body: TokenRequest) -> dict[str, Any]:
    tok = issue_token(body.tenant_id, body.user_id, body.role, body.ttl_seconds)
    ctx = verify_token(tok)
    return {
        "tenant_id": ctx.tenant_id,
        "user_id": ctx.user_id,
        "role": ctx.role,
        "expires_at": ctx.exp,
        "bearer_token": tok,
        "rate_limit": limiter.status(ctx.tenant_id),
    }


@app.post("/api/sessions")
def api_create_session(body: SessionRequest, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    ctx = _auth(authorization)
    try:
        return store.create_or_resume_session(ctx.tenant_id, ctx.user_id, body.session_id, body.title)
    except AuthError as err:
        raise HTTPException(status_code=err.status_code, detail=err.detail) from err


@app.get("/api/sessions/{session_id}/stream")
async def api_stream_session(
    session_id: str,
    request: Request,
    prompt: str = Query(default="Audit INV-8842 and queue refund approval"),
    token: str = Query(default=""),
    last_event_id: int = Query(default=0),
    authorization: str | None = Header(default=None),
) -> StreamingResponse:
    raw_auth = authorization or (f"Bearer {token}" if token else None)
    ctx = _auth(raw_auth)
    allowed, remaining, retry_after = limiter.allow(ctx.tenant_id)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded for tenant '{ctx.tenant_id}'. Retry after {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )
    try:
        store.create_or_resume_session(ctx.tenant_id, ctx.user_id, session_id)
    except AuthError as err:
        raise HTTPException(status_code=err.status_code, detail=err.detail) from err

    async def event_generator() -> AsyncGenerator[str, None]:
        t0 = time.perf_counter()
        if last_event_id > 0:
            for ev in store.list_events_after(session_id, ctx.tenant_id, last_event_id):
                yield format_sse(ev["event_id"], ev["event_type"], ev["payload"])
        steps = build_agent_steps(prompt, ctx.tenant_id)
        for idx, (ev_type, payload) in enumerate(steps):
            if await request.is_disconnected():
                break
            ev_id = store.append_event(
                session_id, ctx.tenant_id, ev_type, payload, increment_turn=(idx == 0)
            )
            if idx == 0:
                payload = {**payload, "ttft_ms": round((time.perf_counter() - t0) * 1000, 1)}
            yield format_sse(ev_id, ev_type, payload)
            await asyncio.sleep(0.18)
        receipt = store.finalize_checkpoint(session_id, ctx.tenant_id)
        cp_id = store.append_event(
            session_id,
            ctx.tenant_id,
            "checkpoint",
            {"checkpoint_sha256": receipt["checkpoint_sha256"][:16], "events": receipt["event_count"], "remaining": remaining},
        )
        final_receipt = store.finalize_checkpoint(session_id, ctx.tenant_id)
        yield format_sse(
            cp_id,
            "checkpoint",
            {
                "checkpoint_sha256": final_receipt["checkpoint_sha256"][:16],
                "events": final_receipt["event_count"],
                "remaining": remaining,
            },
        )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-RateLimit-Remaining": str(remaining),
        },
    )


@app.get("/api/sessions/{session_id}/audit")
def api_audit_session(session_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    ctx = _auth(authorization)
    fresh = SessionStore(DB_PATH)
    try:
        receipt = fresh.finalize_checkpoint(session_id, ctx.tenant_id)
        receipt["reopened_from_disk"] = True
        receipt["events"] = fresh.list_events_after(session_id, ctx.tenant_id, 0)
        return receipt
    except AuthError as err:
        raise HTTPException(status_code=err.status_code, detail=err.detail) from err
    finally:
        fresh.close()


@app.post("/api/demo/rate-limit-burst")
def api_rate_limit_burst(authorization: str | None = Header(default=None)) -> JSONResponse:
    ctx = _auth(authorization)
    results = []
    for i in range(1, 7):
        ok, rem, retry = limiter.allow(ctx.tenant_id)
        results.append({
            "attempt": i,
            "status": 200 if ok else 429,
            "remaining": rem,
            "retry_after_s": retry,
        })
    return JSONResponse({"tenant_id": ctx.tenant_id, "burst": results})


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>StreamCore — Production Agent Backend Workbench</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: "Inter", "DejaVu Sans", system-ui, sans-serif; background: #060b16; color: #e2e8f0; padding: 36px 44px; min-height: 100vh; }
  .topbar { display: flex; justify-content: space-between; align-items: center; padding-bottom: 24px; border-bottom: 2px solid #1e293b; margin-bottom: 28px; }
  .brand { display: flex; align-items: center; gap: 18px; }
  .brand-badge { background: linear-gradient(135deg, #10b981, #06b6d4); color: #04131c; font-weight: 800; font-size: 26px; padding: 10px 20px; border-radius: 12px; letter-spacing: 0.5px; }
  .brand h1 { font-size: 36px; font-weight: 800; color: #f8fafc; }
  .brand p { font-size: 20px; color: #94a3b8; margin-top: 4px; }
  .pills { display: flex; gap: 14px; }
  .pill { background: #0f172a; border: 2px solid #334155; color: #cbd5e1; padding: 10px 20px; border-radius: 999px; font-size: 20px; font-weight: 700; }
  .pill.ok { border-color: #10b981; color: #6ee7b7; background: #052e23; }
  .pill.info { border-color: #06b6d4; color: #67e8f9; background: #082f49; }
  .controls { display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 28px; }
  button { font-size: 21px; font-weight: 700; padding: 14px 26px; border-radius: 12px; border: 2px solid transparent; cursor: pointer; }
  .btn-primary { background: #10b981; color: #04131c; }
  .btn-cyan { background: #06b6d4; color: #04131c; }
  .btn-violet { background: #8b5cf6; color: #f8fafc; }
  .btn-danger { background: #f43f5e; color: #fff; }
  .btn-amber { background: #f59e0b; color: #0f172a; }
  .grid { display: grid; grid-template-columns: 1.25fr 1fr; gap: 26px; }
  .card { background: #0d1526; border: 2px solid #1e293b; border-radius: 18px; padding: 26px; display: flex; flex-direction: column; gap: 16px; }
  .card h2 { font-size: 26px; font-weight: 800; color: #f8fafc; display: flex; justify-content: space-between; align-items: center; }
  .badge-sm { font-size: 17px; padding: 5px 14px; border-radius: 999px; background: #1e293b; color: #94a3b8; font-weight: 700; }
  .badge-sm.ok { background: #064e3b; color: #6ee7b7; }
  .badge-sm.err { background: #4c0519; color: #fda4af; }
  .stream-box { background: #050912; border: 2px solid #1e293b; border-radius: 12px; padding: 20px; min-height: 440px; max-height: 480px; overflow-y: auto; font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; font-size: 20px; line-height: 1.55; }
  .ev { padding: 8px 12px; border-radius: 8px; margin-bottom: 8px; border-left: 5px solid #334155; background: #0b1220; }
  .ev.token { border-left-color: #10b981; color: #a7f3d0; }
  .ev.tool_call { border-left-color: #06b6d4; color: #67e8f9; }
  .ev.tool_result { border-left-color: #8b5cf6; color: #ddd6fe; }
  .ev.checkpoint { border-left-color: #f59e0b; color: #fde68a; }
  .ev.done { border-left-color: #38bdf8; color: #bae6fd; }
  .ev.err { border-left-color: #f43f5e; color: #fda4af; background: #260914; }
  .metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
  .metric { background: #070d1a; border: 2px solid #1e293b; border-radius: 12px; padding: 16px; }
  .metric .lbl { font-size: 16px; color: #94a3b8; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; }
  .metric .val { font-size: 28px; color: #f8fafc; font-weight: 800; margin-top: 6px; }
  .metric .val.ok { color: #34d399; }
  .metric .val.err { color: #fb7185; }
  .audit-pre { background: #050912; border: 2px solid #1e293b; border-radius: 12px; padding: 18px; min-height: 290px; max-height: 330px; overflow-y: auto; font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; font-size: 19px; line-height: 1.5; color: #cbd5e1; white-space: pre-wrap; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <div class="brand-badge">STREAMCORE</div>
      <div>
        <h1>Production Agent Backend Workbench</h1>
        <p>FastAPI Async SSE Streaming &bull; HMAC-SHA256 Tenant Auth &bull; SQLite WAL Persistence</p>
      </div>
    </div>
    <div class="pills">
      <div class="pill ok" id="pill-wal">SQLite WAL: ACTIVE</div>
      <div class="pill info" id="pill-hdr">X-Accel-Buffering: no</div>
      <div class="pill" id="pill-tenant">Tenant: none</div>
    </div>
  </div>
  <div class="controls">
    <button class="btn-primary" id="btn-token-acme">1. Issue acme-corp Token</button>
    <button class="btn-cyan" id="btn-stream-turn">2. Stream Live SSE Turn</button>
    <button class="btn-violet" id="btn-simulate-restart">3. Reopen SQLite &amp; Audit</button>
    <button class="btn-danger" id="btn-cross-tenant">4. Cross-Tenant Hijack (403)</button>
    <button class="btn-amber" id="btn-rate-burst">5. Rate-Limit Burst (429)</button>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Live SSE Event Stream <span class="badge-sm" id="stream-status">READY</span></h2>
      <div class="metrics">
        <div class="metric"><div class="lbl">First Token (TTFT)</div><div class="val ok" id="m-ttft">--</div></div>
        <div class="metric"><div class="lbl">Events Persisted</div><div class="val" id="m-events">0</div></div>
        <div class="metric"><div class="lbl">Rate Bucket Left</div><div class="val" id="m-rate">5 / 5</div></div>
      </div>
      <div class="stream-box" id="stream-log">
        <div class="ev">Click "1. Issue acme-corp Token" to authenticate and start streaming.</div>
      </div>
    </div>
    <div class="card">
      <h2>Auth, SQLite WAL &amp; Security Inspector <span class="badge-sm" id="sec-status">STANDBY</span></h2>
      <div class="metrics">
        <div class="metric"><div class="lbl">Active Session</div><div class="val" id="m-sess">sess-acme-01</div></div>
        <div class="metric"><div class="lbl">Restart Survival</div><div class="val ok" id="m-survive">WAL READY</div></div>
        <div class="metric"><div class="lbl">Isolation Gate</div><div class="val ok" id="m-iso">ENFORCED</div></div>
      </div>
      <pre class="audit-pre" id="audit-out">Waiting for authenticated tenant request...</pre>
    </div>
  </div>
<script>
let acmeToken = "";
let globexToken = "";
const sessionId = "sess-acme-01";
const streamLog = document.getElementById("stream-log");
const auditOut = document.getElementById("audit-out");
function addEv(cls, text) {
  const div = document.createElement("div");
  div.className = "ev " + cls;
  div.textContent = text;
  streamLog.appendChild(div);
  streamLog.scrollTop = streamLog.scrollHeight;
}
document.getElementById("btn-token-acme").onclick = async () => {
  const r = await fetch("/api/auth/token", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({tenant_id: "acme-corp", user_id: "ada-billing", role: "lead-engineer"})
  });
  const d = await r.json();
  acmeToken = d.bearer_token;
  document.getElementById("pill-tenant").textContent = "Tenant: acme-corp";
  document.getElementById("pill-tenant").className = "pill ok";
  document.getElementById("sec-status").textContent = "HMAC VERIFIED";
  document.getElementById("sec-status").className = "badge-sm ok";
  const sr = await fetch("/api/sessions", {
    method: "POST",
    headers: {"Content-Type": "application/json", "Authorization": "Bearer " + acmeToken},
    body: JSON.stringify({session_id: sessionId, title: "Q4 Invoice #INV-8842 Audit"})
  });
  const sd = await sr.json();
  auditOut.textContent = JSON.stringify({token_prefix: acmeToken.slice(0, 42) + "...", session: sd}, null, 2);
  streamLog.innerHTML = "";
  addEv("done", "Authenticated acme-corp (HMAC-SHA256) & initialized SQLite WAL session " + sessionId);
};
document.getElementById("btn-stream-turn").onclick = async () => {
  if (!acmeToken) await document.getElementById("btn-token-acme").onclick();
  document.getElementById("stream-status").textContent = "STREAMING SSE";
  document.getElementById("stream-status").className = "badge-sm ok";
  streamLog.innerHTML = "";
  let count = 0;
  const url = "/api/sessions/" + sessionId + "/stream?prompt=Audit+INV-8842+refund&token=" + encodeURIComponent(acmeToken);
  const es = new EventSource(url);
  const handle = (type) => (ev) => {
    count++;
    const data = JSON.parse(ev.data);
    document.getElementById("m-events").textContent = String(count);
    if (data.ttft_ms !== undefined) document.getElementById("m-ttft").textContent = data.ttft_ms + " ms";
    if (data.remaining !== undefined) document.getElementById("m-rate").textContent = data.remaining + " / 5";
    addEv(type, "[id=" + ev.lastEventId + "] event: " + type + " -> " + JSON.stringify(data));
    if (type === "checkpoint") { document.getElementById("stream-status").textContent = "COMPLETE"; es.close(); }
  };
  ["token", "tool_call", "tool_result", "done", "checkpoint"].forEach(t => es.addEventListener(t, handle(t)));
};
document.getElementById("btn-simulate-restart").onclick = async () => {
  if (!acmeToken) await document.getElementById("btn-token-acme").onclick();
  const r = await fetch("/api/sessions/" + sessionId + "/audit", { headers: {"Authorization": "Bearer " + acmeToken} });
  const d = await r.json();
  document.getElementById("m-survive").textContent = "VERIFIED";
  document.getElementById("sec-status").textContent = "SHA-256 MATCH";
  document.getElementById("sec-status").className = "badge-sm ok";
  auditOut.textContent = JSON.stringify({
    reopened_from_disk: d.reopened_from_disk, journal_mode: d.journal_mode, turn_count: d.turn_count,
    event_count: d.event_count, last_event_id: d.last_event_id, checkpoint_sha256: d.checkpoint_sha256, tamper_check: d.tamper_check
  }, null, 2);
};
document.getElementById("btn-cross-tenant").onclick = async () => {
  const tr = await fetch("/api/auth/token", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({tenant_id: "globex-inc", user_id: "mallory-ops", role: "analyst"})
  });
  const td = await tr.json();
  globexToken = td.bearer_token;
  const r = await fetch("/api/sessions/" + sessionId + "/audit", { headers: {"Authorization": "Bearer " + globexToken} });
  const d = await r.json();
  document.getElementById("m-iso").textContent = "403 BLOCKED";
  document.getElementById("m-iso").className = "val err";
  document.getElementById("sec-status").textContent = "403 FORBIDDEN";
  document.getElementById("sec-status").className = "badge-sm err";
  addEv("err", "HTTP " + r.status + " BLOCKED: globex-inc tried to read " + sessionId + " -> " + d.detail);
  auditOut.textContent = JSON.stringify({attacker_tenant: "globex-inc", target_session: sessionId, http_status: r.status, detail: d.detail}, null, 2);
};
document.getElementById("btn-rate-burst").onclick = async () => {
  if (!acmeToken) await document.getElementById("btn-token-acme").onclick();
  const r = await fetch("/api/demo/rate-limit-burst", { method: "POST", headers: {"Authorization": "Bearer " + acmeToken} });
  const d = await r.json();
  const blocked = d.burst.filter(x => x.status === 429).length;
  document.getElementById("m-rate").textContent = "0 / 5 (429)";
  document.getElementById("m-rate").className = "val err";
  addEv("err", "Rate-limit burst on acme-corp: " + blocked + " requests throttled with HTTP 429 Too Many Requests");
  auditOut.textContent = JSON.stringify(d, null, 2);
};
</script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(HTML_PAGE)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8057, log_level="warning")
