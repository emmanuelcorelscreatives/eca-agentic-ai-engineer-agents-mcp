#!/usr/bin/env python3
"""MCP Host Config Studio & Validator Web UI (Lesson 15) on http://127.0.0.1:8015.

Lets learners switch between Cursor (.cursor/mcp.json), Claude Desktop
(claude_desktop_config.json), and Custom CLI Host, run real host doctor
validation checks, and trigger live MCP tools/call tests with JSON-RPC trace output.
"""

from __future__ import annotations

import json
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from agent.cli_host import CLAUDE_DESKTOP_PATHS, PROJECT_ROOT, run_doctor, run_live_session

HOST_CONFIGS = {
    "cursor": {
        "label": "Cursor",
        "filename": ".cursor/mcp.json",
        "path": PROJECT_ROOT / ".cursor" / "mcp.json",
        "scope": "Project-scoped (.cursor/mcp.json) or Global (~/.cursor/mcp.json)",
        "transports": ["STDIO", "Streamable HTTP"],
        "default_server": "workspace-ops-http",
    },
    "claude": {
        "label": "Claude Desktop",
        "filename": "claude_desktop_config.json",
        "path": PROJECT_ROOT / "configs" / "claude_desktop_config.json",
        "scope": "OS-specific user config (requires absolute binary path for GUI PATH safety)",
        "transports": ["STDIO"],
        "default_server": "workspace-ops",
    },
    "cli": {
        "label": "Custom CLI Host",
        "filename": ".cursor/mcp.json (direct parser)",
        "path": PROJECT_ROOT / ".cursor" / "mcp.json",
        "scope": "Headless terminal & CI agent runner parsing standard mcpServers JSON",
        "transports": ["STDIO", "Streamable HTTP"],
        "default_server": "workspace-ops-stdio",
    },
}

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>MCP Host Config Studio & Validator — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #070d1a;
    --panel: #0f172a;
    --panel-2: #162036;
    --border: #253552;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --cyan: #38bdf8;
    --green: #22c55e;
    --amber: #f59e0b;
    --red: #ef4444;
    --purple: #a78bfa;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 15% 10%, #10203e 0%, var(--bg) 55%);
    color: var(--text);
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    min-height: 100vh;
    padding: 28px 36px;
  }
  .topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 24px;
    padding-bottom: 18px;
    border-bottom: 1px solid var(--border);
  }
  .brand h1 { font-size: 28px; font-weight: 800; letter-spacing: -0.02em; color: #f8fafc; }
  .brand p { font-size: 15px; color: var(--muted); margin-top: 4px; }
  .pill {
    display: inline-flex; align-items: center; gap: 8px;
    background: rgba(56, 189, 248, 0.12); border: 1px solid rgba(56, 189, 248, 0.35);
    color: var(--cyan); padding: 8px 16px; border-radius: 999px; font-size: 14px; font-weight: 600;
  }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--green); box-shadow: 0 0 10px var(--green); }
  .tabs { display: flex; gap: 14px; margin-bottom: 22px; }
  .tab {
    flex: 1; background: var(--panel); border: 1px solid var(--border); color: var(--text);
    padding: 16px 20px; border-radius: 14px; cursor: pointer; text-align: left;
    transition: all 0.18s ease;
  }
  .tab:hover { border-color: var(--cyan); background: var(--panel-2); }
  .tab.active {
    border-color: var(--cyan);
    background: linear-gradient(135deg, rgba(56, 189, 248, 0.16), rgba(15, 23, 42, 0.95));
    box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.4), 0 12px 30px rgba(0, 0, 0, 0.35);
  }
  .tab-title { font-size: 19px; font-weight: 700; display: flex; justify-content: space-between; align-items: center; }
  .tab-sub { font-size: 13px; color: var(--muted); margin-top: 6px; font-family: 'Cascadia Code', monospace; }
  .badge { font-size: 12px; padding: 3px 10px; border-radius: 999px; background: rgba(167, 139, 250, 0.18); color: var(--purple); font-weight: 700; }
  .grid { display: grid; grid-template-columns: 1.05fr 1fr; gap: 22px; }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px; padding: 20px 22px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.25);
  }
  .card-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
  .card-title { font-size: 18px; font-weight: 700; color: #f8fafc; }
  .btn {
    background: linear-gradient(135deg, #0284c7, #2563eb); color: #fff; border: none;
    padding: 10px 18px; border-radius: 10px; font-size: 14px; font-weight: 700; cursor: pointer;
    transition: transform 0.12s ease, filter 0.12s ease;
  }
  .btn:hover { filter: brightness(1.12); transform: translateY(-1px); }
  .btn-green { background: linear-gradient(135deg, #16a34a, #059669); }
  pre {
    background: #060b16; border: 1px solid #1e293b; border-radius: 12px; padding: 16px;
    font-family: 'Cascadia Code', 'Fira Code', monospace; font-size: 14px; line-height: 1.55;
    color: #cbd5e1; overflow-x: auto; max-height: 360px; overflow-y: auto;
  }
  .check-list { display: flex; flex-direction: column; gap: 10px; }
  .check-row {
    background: var(--panel-2); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
    display: flex; align-items: flex-start; gap: 12px;
  }
  .st {
    font-size: 12px; font-weight: 800; padding: 3px 9px; border-radius: 6px; min-width: 58px; text-align: center;
  }
  .st-PASS { background: rgba(34, 197, 94, 0.18); color: var(--green); border: 1px solid rgba(34, 197, 94, 0.4); }
  .st-WARN { background: rgba(245, 158, 11, 0.18); color: var(--amber); border: 1px solid rgba(245, 158, 11, 0.4); }
  .st-INFO { background: rgba(56, 189, 248, 0.18); color: var(--cyan); border: 1px solid rgba(56, 189, 248, 0.4); }
  .st-FAIL { background: rgba(239, 68, 68, 0.18); color: var(--red); border: 1px solid rgba(239, 68, 68, 0.4); }
  .check-name { font-weight: 700; font-size: 14px; color: #f8fafc; }
  .check-detail { font-size: 13px; color: var(--muted); margin-top: 3px; line-height: 1.4; }
  .controls { display: flex; gap: 10px; margin-bottom: 14px; flex-wrap: wrap; }
  select, input {
    background: #060b16; border: 1px solid var(--border); color: var(--text);
    padding: 9px 12px; border-radius: 9px; font-size: 14px; font-family: 'Cascadia Code', monospace;
  }
  select { min-width: 210px; }
  input { flex: 1; min-width: 180px; }
  .os-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 14px; }
  .os-box { background: #060b16; border: 1px solid #1e293b; border-radius: 10px; padding: 10px 12px; }
  .os-box strong { color: var(--cyan); font-size: 13px; display: block; margin-bottom: 4px; }
  .os-box code { font-size: 12px; color: #cbd5e1; word-break: break-all; font-family: 'Cascadia Code', monospace; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>MCP Host Config Studio &amp; Validator</h1>
      <p>One Custom MCP Server (workspace-ops) &rarr; Three Real Hosts (Cursor, Claude Desktop &amp; Custom CLI Agent)</p>
    </div>
    <div class="pill"><span class="dot"></span> Server Ready: workspace-ops (STDIO + :3015/mcp)</div>
  </div>

  <div class="tabs">
    <button id="tab-cursor" class="tab active" onclick="selectHost('cursor')">
      <div class="tab-title">Cursor IDE <span class="badge">STDIO + HTTP</span></div>
      <div class="tab-sub">.cursor/mcp.json</div>
    </button>
    <button id="tab-claude" class="tab" onclick="selectHost('claude')">
      <div class="tab-title">Claude Desktop <span class="badge">STDIO</span></div>
      <div class="tab-sub">claude_desktop_config.json</div>
    </button>
    <button id="tab-cli" class="tab" onclick="selectHost('cli')">
      <div class="tab-title">Custom CLI Agent <span class="badge">Direct Parser</span></div>
      <div class="tab-sub">agent/cli_host.py</div>
    </button>
  </div>

  <div class="grid">
    <div class="card">
      <div class="card-head">
        <div class="card-title" id="cfg-title">Cursor Config (.cursor/mcp.json)</div>
        <button id="btn-doctor" class="btn" onclick="runDoctor()">Run Host Doctor</button>
      </div>
      <pre id="cfg-json">Loading configuration...</pre>
      <div class="os-grid" id="os-paths"></div>
    </div>

    <div class="card">
      <div class="card-head">
        <div class="card-title">Live Host Readiness Checks</div>
        <span id="doctor-summary" style="font-size:13px; color:var(--cyan); font-weight:700;">Ready</span>
      </div>
      <div id="check-list" class="check-list"></div>
    </div>
  </div>

  <div class="card" style="margin-top: 22px;">
    <div class="card-head">
      <div class="card-title">Live MCP Host Handshake &amp; JSON-RPC Tool Call Test</div>
      <button id="btn-call" class="btn btn-green" onclick="runToolCall()">Execute Live tools/call</button>
    </div>
    <div class="controls">
      <select id="sel-server"></select>
      <select id="sel-tool" onchange="syncDefaultArgs()">
        <option value="search_runbooks">search_runbooks</option>
        <option value="check_service_health">check_service_health</option>
        <option value="list_project_files">list_project_files</option>
      </select>
      <input id="inp-args" value='{"query": "ENOENT"}' />
    </div>
    <pre id="trace-out">Click "Execute Live tools/call" to run initialize -&gt; list_tools -&gt; list_resources -&gt; call_tool through the selected host config.</pre>
  </div>

<script>
let currentHost = 'cursor';
let hostMeta = {};

function syncDefaultArgs() {
  const t = document.getElementById('sel-tool').value;
  const inp = document.getElementById('inp-args');
  if (t === 'search_runbooks') inp.value = '{"query": "ENOENT"}';
  else if (t === 'check_service_health') inp.value = '{"service_name": "mcp-proxy"}';
  else inp.value = '{"subdir": "."}';
}

async function selectHost(host) {
  currentHost = host;
  document.querySelectorAll('.tab').forEach(el => el.classList.remove('active'));
  document.getElementById('tab-' + host).classList.add('active');

  const res = await fetch('/api/config?host=' + host);
  const data = await res.json();
  hostMeta = data;
  document.getElementById('cfg-title').textContent = data.label + ' Config (' + data.filename + ')';
  document.getElementById('cfg-json').textContent = data.raw_json;

  const sel = document.getElementById('sel-server');
  sel.innerHTML = '';
  data.server_names.forEach(s => {
    const opt = document.createElement('option');
    opt.value = s;
    opt.textContent = s;
    if (s === data.default_server) opt.selected = true;
    sel.appendChild(opt);
  });

  const osEl = document.getElementById('os-paths');
  osEl.innerHTML = Object.entries(data.claude_desktop_os_paths).map(([os, p]) =>
    '<div class="os-box"><strong>' + os + ' (Claude Desktop)</strong><code>' + p + '</code></div>'
  ).join('');

  await runDoctor();
}

async function runDoctor() {
  document.getElementById('doctor-summary').textContent = 'Running checks...';
  const res = await fetch('/api/doctor?host=' + currentHost);
  const data = await res.json();
  const list = document.getElementById('check-list');
  list.innerHTML = '';
  let passCount = 0, totalCount = 0;
  data.servers.forEach(srv => {
    srv.checks.forEach(c => {
      totalCount++;
      if (c.status === 'PASS') passCount++;
      const row = document.createElement('div');
      row.className = 'check-row';
      row.innerHTML =
        '<span class="st st-' + c.status + '">' + c.status + '</span>' +
        '<div><div class="check-name">' + srv.server + ' &middot; ' + c.check + '</div>' +
        '<div class="check-detail">' + c.detail + '</div></div>';
      list.appendChild(row);
    });
  });
  document.getElementById('doctor-summary').textContent = passCount + '/' + totalCount + ' checks PASS';
}

async function runToolCall() {
  const out = document.getElementById('trace-out');
  out.textContent = 'Connecting to MCP server via ' + currentHost + ' config...';
  const payload = {
    host: currentHost,
    server: document.getElementById('sel-server').value,
    tool: document.getElementById('sel-tool').value,
    args: JSON.parse(document.getElementById('inp-args').value),
  };
  const res = await fetch('/api/call', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  out.textContent = JSON.stringify(data, null, 2);
}

selectHost('cursor');
</script>
</body>
</html>
"""


async def index(request: Request) -> HTMLResponse:
    return HTMLResponse(HTML_PAGE)


async def api_config(request: Request) -> JSONResponse:
    host = request.query_params.get("host", "cursor")
    meta = HOST_CONFIGS.get(host, HOST_CONFIGS["cursor"])
    raw_text = meta["path"].read_text(encoding="utf-8")
    parsed = json.loads(raw_text)
    return JSONResponse({
        "host": host,
        "label": meta["label"],
        "filename": meta["filename"],
        "scope": meta["scope"],
        "transports": meta["transports"],
        "default_server": meta["default_server"],
        "server_names": list(parsed["mcpServers"].keys()),
        "raw_json": raw_text,
        "claude_desktop_os_paths": CLAUDE_DESKTOP_PATHS,
    })


async def api_doctor(request: Request) -> JSONResponse:
    host = request.query_params.get("host", "cursor")
    meta = HOST_CONFIGS.get(host, HOST_CONFIGS["cursor"])
    profile = "claude-desktop" if host == "claude" else ("cli" if host == "cli" else "cursor")
    report = run_doctor(meta["path"], host_profile=profile)
    return JSONResponse(report)


async def api_call(request: Request) -> JSONResponse:
    body = await request.json()
    host = body.get("host", "cursor")
    meta = HOST_CONFIGS.get(host, HOST_CONFIGS["cursor"])
    server = body.get("server")
    tool = body.get("tool", "search_runbooks")
    tool_args = body.get("args", {"query": "ENOENT"})
    try:
        result = await run_live_session(meta["path"], server, tool, tool_args)
        return JSONResponse({"ok": True, "trace": result})
    except Exception as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=500)


app = Starlette(
    routes=[
        Route("/", index),
        Route("/api/config", api_config),
        Route("/api/doctor", api_doctor),
        Route("/api/call", api_call, methods=["POST"]),
    ]
)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8015, log_level="warning")
