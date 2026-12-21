#!/usr/bin/env python3
"""Interactive FastMCP Primitives Explorer GUI (Resources, Templates & Prompts)."""

import asyncio, json, sys
from pathlib import Path
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route
import uvicorn

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError

SERVER = str(Path(__file__).with_name("server.py"))

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>FastMCP Primitives Explorer — Resources, Templates &amp; Prompts</title>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 28px 36px;
    font-family: "Inter", "Segoe UI", system-ui, sans-serif;
    background: radial-gradient(circle at top right, #0f1d38 0%, #070d1a 70%);
    color: #f1f5f9;
  }
  header {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 2px solid #1e293b; padding-bottom: 18px; margin-bottom: 24px;
  }
  .brand h1 { margin: 0; font-size: 32px; font-weight: 800; color: #38bdf8; letter-spacing: -0.5px; }
  .brand p { margin: 6px 0 0; font-size: 18px; color: #94a3b8; }
  .status-pill {
    background: rgba(16, 185, 129, 0.16); border: 2px solid #10b981;
    color: #34d399; font-weight: 700; font-size: 17px; padding: 10px 20px; border-radius: 999px;
  }
  .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; }
  .card {
    background: rgba(15, 23, 42, 0.92); border: 2px solid #1e293b; border-radius: 18px;
    padding: 24px; display: flex; flex-direction: column; gap: 16px;
    box-shadow: 0 18px 40px rgba(0,0,0,0.45);
  }
  .card.cyan { border-top: 5px solid #38bdf8; }
  .card.amber { border-top: 5px solid #f59e0b; }
  .card.green { border-top: 5px solid #10b981; }
  .card h2 { margin: 0; font-size: 23px; font-weight: 800; }
  .card.cyan h2 { color: #38bdf8; }
  .card.amber h2 { color: #fbbf24; }
  .card.green h2 { color: #34d399; }
  .uri {
    font-family: "Cascadia Code", "DejaVu Sans Mono", monospace;
    background: #020617; border: 1px solid #334155; border-radius: 10px;
    padding: 10px 14px; font-size: 16px; color: #e2e8f0;
  }
  label { font-size: 15px; color: #94a3b8; font-weight: 600; display: block; margin-bottom: 6px; }
  .row { display: flex; gap: 12px; align-items: flex-end; }
  .field { flex: 1; }
  input, select {
    width: 100%; padding: 12px 14px; font-size: 17px; border-radius: 10px;
    border: 1.5px solid #334155; background: #020617; color: #f8fafc;
    font-family: "Cascadia Code", monospace;
  }
  button {
    padding: 13px 20px; border: none; border-radius: 10px; font-size: 17px;
    font-weight: 700; cursor: pointer; transition: transform 0.1s;
  }
  button:active { transform: scale(0.98); }
  .btn-cyan { background: #0284c7; color: #fff; }
  .btn-amber { background: #d97706; color: #fff; }
  .btn-green { background: #059669; color: #fff; }
  pre {
    margin: 0; background: #020617; border: 1.5px solid #1e293b; border-radius: 12px;
    padding: 16px; font-family: "Cascadia Code", "DejaVu Sans Mono", monospace;
    font-size: 18px; line-height: 1.55; color: #e2e8f0; white-space: pre-wrap;
    min-height: 520px; overflow-y: auto;
  }
  .err { border-color: #ef4444 !important; color: #fca5a5 !important; background: rgba(127, 29, 29, 0.25) !important; }
  .msg-box {
    background: #020617; border: 1.5px solid #1e293b; border-radius: 12px;
    padding: 14px 16px; margin-bottom: 12px;
  }
  .role {
    display: inline-block; font-size: 13px; font-weight: 800; text-transform: uppercase;
    padding: 4px 10px; border-radius: 6px; margin-bottom: 8px;
  }
  .role.user { background: rgba(56,189,248,0.2); color: #38bdf8; }
  .role.assistant { background: rgba(16,185,129,0.2); color: #34d399; }
  .msg-text { font-size: 18px; line-height: 1.55; color: #e2e8f0; font-family: "Cascadia Code", monospace; }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>FastMCP Primitives Explorer</h1>
      <p>Live STDIO Connection to ops-primitives-server — Resources, URI Templates &amp; Prompts</p>
    </div>
    <div class="status-pill" id="conn-pill">MCP STDIO Connected</div>
  </header>

  <div class="grid">
    <section class="card cyan">
      <h2>1. Static Resource</h2>
      <div class="uri">config://ops/environment</div>
      <button class="btn-cyan" id="btn-read-config" onclick="readConfig()">Read Static Resource</button>
      <pre id="out-config">Click "Read Static Resource" to query config://ops/environment via resources/read...</pre>
    </section>

    <section class="card amber">
      <h2>2. Dynamic Resource Template</h2>
      <div class="uri">runbook://{service}</div>
      <div class="row">
        <div class="field">
          <label for="svc-input">Service Parameter</label>
          <input id="svc-input" value="payments" placeholder="payments, auth, search" />
        </div>
        <button class="btn-amber" id="btn-read-runbook" onclick="readRunbook()">Fetch Runbook</button>
      </div>
      <pre id="out-runbook">Enter a service name (payments, auth, search) and click "Fetch Runbook"...</pre>
    </section>

    <section class="card green">
      <h2>3. Reusable Prompt Template</h2>
      <div class="uri">incident_triage_prompt(service, severity)</div>
      <div class="row">
        <div class="field">
          <label for="p-svc">service</label>
          <select id="p-svc">
            <option value="payments">payments</option>
            <option value="auth">auth</option>
            <option value="search">search</option>
          </select>
        </div>
        <div class="field">
          <label for="p-sev">severity</label>
          <select id="p-sev">
            <option value="sev1">sev1</option>
            <option value="sev2" selected>sev2</option>
            <option value="sev3">sev3</option>
          </select>
        </div>
        <button class="btn-green" id="btn-render-prompt" onclick="renderPrompt()">Render Prompt</button>
      </div>
      <div id="out-prompt" style="min-height: 520px;">
        <pre>Select service + severity and click "Render Prompt" to call prompts/get...</pre>
      </div>
    </section>
  </div>

<script>
async function readConfig() {
  const pre = document.getElementById("out-config");
  pre.classList.remove("err");
  pre.textContent = "Calling resources/read config://ops/environment ...";
  const r = await fetch("/api/read_resource?uri=" + encodeURIComponent("config://ops/environment"));
  const data = await r.json();
  if (!data.ok) { pre.classList.add("err"); pre.textContent = "MCP Error: " + data.error; return; }
  pre.textContent = data.text;
}

async function readRunbook() {
  const svc = document.getElementById("svc-input").value.trim();
  const pre = document.getElementById("out-runbook");
  pre.classList.remove("err");
  pre.textContent = "Calling resources/read runbook://" + svc + " ...";
  const r = await fetch("/api/read_resource?uri=" + encodeURIComponent("runbook://" + svc));
  const data = await r.json();
  if (!data.ok) { pre.classList.add("err"); pre.textContent = "MCP Error:\n" + data.error; return; }
  pre.textContent = data.text;
}

async function renderPrompt() {
  const svc = document.getElementById("p-svc").value;
  const sev = document.getElementById("p-sev").value;
  const box = document.getElementById("out-prompt");
  box.innerHTML = "<pre>Calling prompts/get incident_triage_prompt ...</pre>";
  const r = await fetch("/api/get_prompt?service=" + encodeURIComponent(svc) + "&severity=" + encodeURIComponent(sev));
  const data = await r.json();
  if (!data.ok) {
    box.innerHTML = '<pre class="err">MCP Error:\n' + data.error + "</pre>";
    return;
  }
  box.innerHTML = data.messages.map(m =>
    '<div class="msg-box"><div class="role ' + m.role + '">' + m.role + '</div><div class="msg-text">' +
    m.text.replace(/&/g, "&amp;").replace(/</g, "&lt;") + '</div></div>'
  ).join("");
}
</script>
</body>
</html>
"""


async def api_read_resource(request: Request):
    uri = request.query_params.get("uri", "")
    params = StdioServerParameters(command=sys.executable, args=[SERVER])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            try:
                res = await session.read_resource(uri)
                return JSONResponse({"ok": True, "uri": uri, "text": res.contents[0].text})
            except McpError as exc:
                return JSONResponse({"ok": False, "uri": uri, "error": str(exc)})
            except BaseException as exc:
                msg = str(exc.exceptions[0]) if hasattr(exc, "exceptions") and exc.exceptions else str(exc)
                return JSONResponse({"ok": False, "uri": uri, "error": msg})


async def homepage(request: Request):
    return HTMLResponse(HTML)


async def api_get_prompt(request: Request):
    svc = request.query_params.get("service", "payments")
    sev = request.query_params.get("severity", "sev2")
    params = StdioServerParameters(command=sys.executable, args=[SERVER])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            try:
                res = await session.get_prompt("incident_triage_prompt", {"service": svc, "severity": sev})
                msgs = [{"role": m.role, "text": m.content.text} for m in res.messages]
                return JSONResponse({"ok": True, "messages": msgs})
            except Exception as exc:
                return JSONResponse({"ok": False, "error": str(exc)})


app = Starlette(routes=[
    Route("/", homepage),
    Route("/api/read_resource", api_read_resource),
    Route("/api/get_prompt", api_get_prompt),
])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8796, log_level="warning")
