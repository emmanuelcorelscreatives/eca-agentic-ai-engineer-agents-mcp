#!/usr/bin/env python3
"""Multi-Server MCP Router Console (Local Web UI on http://127.0.0.1:8014)."""

from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from client.router_client import MultiServerMCPRouter

router_client = MultiServerMCPRouter()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await router_client.connect_all()
    try:
        yield
    finally:
        await router_client.close()


app = FastAPI(title="Multi-Server MCP Router Console", lifespan=lifespan)


class ToolCallRequest(BaseModel):
    namespaced_tool: str
    arguments: dict[str, Any] = {}


@app.get("/api/overview")
async def get_overview():
    tools = [
        {
            "namespaced_name": route.namespaced_name,
            "server_name": route.server_name,
            "original_name": route.original_name,
            "transport": route.transport,
            "description": route.description,
            "input_schema": route.input_schema,
            "collided": route.original_name in router_client.collisions,
        }
        for route in router_client.registry.values()
    ]
    return {
        "servers": list(router_client.servers_meta.values()),
        "collisions": router_client.collisions,
        "tools": tools,
    }


@app.post("/api/call")
async def call_routed_tool(req: ToolCallRequest):
    try:
        return await router_client.call_tool(req.namespaced_tool, req.arguments)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Multi-Server MCP Router Console — Emmanuel Corels Academy</title>
  <style>
    :root {
      --bg: #0b1120;
      --panel: #111827;
      --panel-2: #1e293b;
      --border: #263449;
      --text: #f8fafc;
      --muted: #94a3b8;
      --cyan: #38bdf8;
      --orange: #fb923c;
      --green: #22c55e;
      --red: #f87171;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Inter", "Segoe UI", system-ui, sans-serif;
      background: radial-gradient(circle at top right, #13223b 0%, var(--bg) 55%);
      color: var(--text);
      padding: 28px 34px;
    }
    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--border);
      padding-bottom: 18px;
      margin-bottom: 24px;
    }
    .brand h1 { margin: 0; font-size: 30px; letter-spacing: -0.02em; }
    .brand p { margin: 6px 0 0; color: var(--muted); font-size: 16px; }
    .stats { display: flex; gap: 14px; }
    .stat-pill {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 18px;
      font-size: 15px;
      font-weight: 600;
    }
    .stat-pill.cyan { border-color: rgba(56, 189, 248, 0.45); color: var(--cyan); }
    .stat-pill.green { border-color: rgba(34, 197, 94, 0.45); color: var(--green); }
    .stat-pill.orange { border-color: rgba(251, 146, 60, 0.5); color: var(--orange); }
    .grid-top { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 22px; }
    .card {
      background: rgba(17, 24, 39, 0.92);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 20px 24px;
    }
    .card h2 {
      margin: 0 0 14px;
      font-size: 20px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .badge {
      display: inline-block;
      padding: 4px 12px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .badge.stdio { background: rgba(56, 189, 248, 0.16); color: var(--cyan); border: 1px solid rgba(56, 189, 248, 0.45); }
    .badge.http { background: rgba(251, 146, 60, 0.16); color: var(--orange); border: 1px solid rgba(251, 146, 60, 0.45); }
    .badge.collision { background: rgba(248, 113, 113, 0.16); color: var(--red); border: 1px solid rgba(248, 113, 113, 0.45); }
    .badge.ok { background: rgba(34, 197, 94, 0.16); color: var(--green); border: 1px solid rgba(34, 197, 94, 0.45); }
    .mono { font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; }
    .server-meta { color: var(--muted); font-size: 15px; line-height: 1.6; }
    .grid-main { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 20px; }
    table { width: 100%; border-collapse: collapse; font-size: 15px; }
    th, td { text-align: left; padding: 13px 10px; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-weight: 600; font-size: 13px; text-transform: uppercase; letter-spacing: 0.05em; }
    tr.selected-row { background: rgba(56, 189, 248, 0.09); }
    .btn {
      background: var(--cyan);
      color: #06121f;
      border: none;
      border-radius: 10px;
      padding: 9px 16px;
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
    }
    .btn.secondary {
      background: var(--panel-2);
      color: var(--text);
      border: 1px solid var(--border);
      padding: 7px 14px;
      font-size: 14px;
    }
    .btn.run {
      width: 100%;
      padding: 13px 18px;
      font-size: 16px;
      background: linear-gradient(90deg, #38bdf8, #22c55e);
      margin-top: 12px;
    }
    label { display: block; font-size: 14px; color: var(--muted); margin-bottom: 6px; margin-top: 12px; }
    select, textarea {
      width: 100%;
      background: #0a101d;
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 11px 14px;
      font-size: 15px;
    }
    textarea { min-height: 92px; resize: vertical; }
    .trace-bar {
      margin-top: 16px;
      padding: 12px 14px;
      border-radius: 10px;
      background: rgba(34, 197, 94, 0.1);
      border: 1px solid rgba(34, 197, 94, 0.35);
      color: var(--green);
      font-size: 14px;
      display: none;
    }
    pre {
      margin: 12px 0 0;
      background: #070b14;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
      font-size: 14.5px;
      line-height: 1.5;
      color: #e2e8f0;
      overflow-x: auto;
      min-height: 215px;
    }
  </style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>Multi-Server MCP Router Console</h1>
      <p>Dynamic Tool Discovery, Collision Namespacing &amp; Live Cross-Transport Routing</p>
    </div>
    <div class="stats">
      <div class="stat-pill cyan" id="stat-servers">2 Connected Servers</div>
      <div class="stat-pill green" id="stat-tools">4 Namespaced Tools</div>
      <div class="stat-pill orange" id="stat-collisions">1 Collision Resolved</div>
    </div>
  </div>

  <div class="grid-top" id="servers-grid"></div>

  <div class="grid-main">
    <div class="card">
      <h2>
        <span>Unified Namespaced Tool Registry</span>
        <span class="badge collision" id="collision-badge">get_status collision resolved</span>
      </h2>
      <table>
        <thead>
          <tr>
            <th>Namespaced Tool</th>
            <th>Server</th>
            <th>Transport</th>
            <th>Original</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody id="tools-tbody"></tbody>
      </table>
    </div>

    <div class="card">
      <h2>
        <span>Live Tool Router</span>
        <span class="badge ok">AsyncExitStack Active</span>
      </h2>
      <label for="tool-select">Selected Namespaced Tool</label>
      <select id="tool-select" class="mono"></select>

      <label for="args-input">JSON Arguments</label>
      <textarea id="args-input" class="mono">{"service": "payments-api"}</textarea>

      <button class="btn run" id="run-btn">Route &amp; Execute Tool</button>

      <div class="trace-bar mono" id="trace-bar"></div>
      <pre class="mono" id="response-box">Select a namespaced tool and click "Route &amp; Execute Tool" to inspect the live JSON-RPC result.</pre>
    </div>
  </div>

  <script>
    const DEFAULT_ARGS = {
      "ops__get_status": { service: "payments-api" },
      "deploy__get_status": { service: "payments-api" },
      "ops__list_incidents": { severity: "high" },
      "deploy__approve_release": { service: "payments-api", version: "v2.15.0-rc2", approver: "emmanuel-corels" }
    };

    function selectTool(name) {
      document.querySelectorAll(".pick-btn").forEach(btn => {
        btn.addEventListener("click", () => selectTool(btn.dataset.pick));
      });

      const sel = document.getElementById("tool-select");
      sel.value = name;
      const args = DEFAULT_ARGS[name] || {};
      document.getElementById("args-input").value = JSON.stringify(args, null, 2);
      document.querySelectorAll("#tools-tbody tr").forEach(tr => {
        tr.classList.toggle("selected-row", tr.dataset.tool === name);
      });
    }

    async function loadOverview() {
      const res = await fetch("/api/overview");
      const data = await res.json();

      document.getElementById("stat-servers").textContent = data.servers.length + " Connected Servers";
      document.getElementById("stat-tools").textContent = data.tools.length + " Namespaced Tools";
      const colNames = Object.keys(data.collisions);
      document.getElementById("stat-collisions").textContent = colNames.length + " Collision Resolved";
      document.getElementById("collision-badge").textContent = colNames.length
        ? colNames.join(", ") + " collision resolved"
        : "0 collisions";

      const grid = document.getElementById("servers-grid");
      grid.innerHTML = data.servers.map(s => {
        const isStdio = s.transport === "stdio";
        return (
          '<div class="card">' +
          '<h2><span class="mono">' + s.name + '</span>' +
          '<span class="badge ' + (isStdio ? 'stdio' : 'http') + '">' + (isStdio ? 'STDIO' : 'Streamable HTTP') + '</span></h2>' +
          '<div class="server-meta">' +
          '<div><strong>Server Info:</strong> <span class="mono">' + s.server_info + '</span> &middot; <strong>' + s.tool_count + ' tools</strong></div>' +
          '<div><strong>Endpoint:</strong> <span class="mono">' + s.endpoint + '</span></div>' +
          '<div>' + s.description + '</div>' +
          '</div></div>'
        );
      }).join("");

      const tbody = document.getElementById("tools-tbody");
      tbody.innerHTML = data.tools.map(t => {
        const isStdio = t.transport === "stdio";
        const colTag = t.collided ? ' <span class="badge collision">resolved</span>' : '';
        return (
          '<tr data-tool="' + t.namespaced_name + '">' +
          '<td class="mono"><strong>' + t.namespaced_name + '</strong>' + colTag + '</td>' +
          '<td class="mono">' + t.server_name + '</td>' +
          '<td><span class="badge ' + (isStdio ? 'stdio' : 'http') + '">' + (isStdio ? 'STDIO' : 'HTTP') + '</span></td>' +
          '<td class="mono">' + t.original_name + '</td>' +
          '<td><button class="btn secondary pick-btn" data-pick="' + t.namespaced_name + '">Select</button></td>' +
          '</tr>'
        );
      }).join("");

      const sel = document.getElementById("tool-select");
      sel.innerHTML = data.tools.map(t => '<option value="' + t.namespaced_name + '">' + t.namespaced_name + '</option>').join("");
      sel.addEventListener("change", () => selectTool(sel.value));
      if (data.tools.length) selectTool(data.tools[0].namespaced_name);
    }

    async function executeTool() {
      const toolName = document.getElementById("tool-select").value;
      const traceBar = document.getElementById("trace-bar");
      const respBox = document.getElementById("response-box");
      let parsedArgs = {};
      try {
        parsedArgs = JSON.parse(document.getElementById("args-input").value || "{}");
      } catch (e) {
        respBox.textContent = "Invalid JSON arguments: " + e.message;
        return;
      }
      respBox.textContent = "Routing tool call...";
      const res = await fetch("/api/call", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ namespaced_tool: toolName, arguments: parsedArgs })
      });
      const data = await res.json();
      if (!res.ok) {
        traceBar.style.display = "none";
        respBox.textContent = JSON.stringify(data, null, 2);
        return;
      }
      traceBar.style.display = "block";
      traceBar.textContent = "ROUTED: " + data.namespaced_tool + " -> " + data.target_server + " (" + data.transport + ") :: " + data.original_tool + " [" + data.elapsed_ms + " ms]";
      respBox.textContent = JSON.stringify(data.result, null, 2);
    }

    document.getElementById("run-btn").addEventListener("click", executeTool);
    loadOverview();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTML_PAGE


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8014, log_level="info")
