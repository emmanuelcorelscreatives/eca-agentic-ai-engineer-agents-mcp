"""Lesson 10: FastMCP Live Tool Explorer GUI (http://127.0.0.1:8795).
Spawns server.py over real STDIO using mcp.ClientSession to inspect auto-generated
JSON Schemas and invoke all three tools live from the browser.
"""

import asyncio
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

LAB_DIR = Path(__file__).resolve().parent


async def mcp_list_tools() -> dict:
    params = StdioServerParameters(command="uv", args=["run", "python", "server.py"], cwd=str(LAB_DIR))
    t0 = time.perf_counter()
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as session:
            init = await session.initialize()
            resp = await session.list_tools()
            ms = round((time.perf_counter() - t0) * 1000, 1)
            return {
                "server_name": init.serverInfo.name,
                "protocol_version": init.protocolVersion,
                "latency_ms": ms,
                "tools": [
                    {
                        "name": t.name,
                        "description": t.description or "",
                        "inputSchema": t.inputSchema,
                    }
                    for t in resp.tools
                ],
            }


async def mcp_call_tool(name: str, arguments: dict) -> dict:
    params = StdioServerParameters(command="uv", args=["run", "python", "server.py"], cwd=str(LAB_DIR))
    t0 = time.perf_counter()
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            res = await session.call_tool(name, arguments=arguments)
            ms = round((time.perf_counter() - t0) * 1000, 1)
            raw_text = res.content[0].text if res.content else ""
            try:
                parsed = json.loads(raw_text)
            except Exception:
                parsed = raw_text
            return {
                "tool": name,
                "arguments": arguments,
                "isError": bool(res.isError),
                "latency_ms": ms,
                "output": parsed,
            }


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>FastMCP Live Tool Explorer — ops-mcp-server</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: #0b1120; color: #e2e8f0;
    font-family: "Inter", "DejaVu Sans", system-ui, sans-serif;
    padding: 36px 44px; min-height: 100vh;
  }
  .topbar {
    display: flex; align-items: center; justify-content: space-between;
    padding-bottom: 24px; border-bottom: 2px solid #1e293b; margin-bottom: 28px;
  }
  .brand h1 { font-size: 40px; font-weight: 800; color: #f8fafc; letter-spacing: -0.5px; }
  .brand h1 span { color: #38bdf8; }
  .brand p { font-size: 22px; color: #94a3b8; margin-top: 6px; }
  .status-pill {
    display: inline-flex; align-items: center; gap: 12px;
    background: rgba(16, 185, 129, 0.14); border: 2px solid #10b981;
    color: #34d399; padding: 12px 24px; border-radius: 999px;
    font-size: 22px; font-weight: 700;
  }
  .dot { width: 14px; height: 14px; border-radius: 50%; background: #10b981; }
  .grid { display: grid; grid-template-columns: 440px 1fr 1.15fr; gap: 28px; }
  .card {
    background: #111b30; border: 2px solid #1e293b; border-radius: 18px;
    padding: 26px; display: flex; flex-direction: column; gap: 18px;
  }
  .card h2 { font-size: 24px; font-weight: 700; color: #38bdf8; text-transform: uppercase; letter-spacing: 0.8px; }
  .tool-btn {
    background: #0f172a; border: 2px solid #334155; border-radius: 14px;
    padding: 20px; text-align: left; cursor: pointer; color: #f8fafc;
    transition: all 0.15s ease;
  }
  .tool-btn:hover { border-color: #38bdf8; }
  .tool-btn.active { background: #172554; border-color: #38bdf8; box-shadow: 0 0 0 3px rgba(56,189,248,0.22); }
  .tool-name { font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; font-size: 24px; font-weight: 700; color: #38bdf8; }
  .tool-desc { font-size: 19px; color: #cbd5e1; margin-top: 8px; line-height: 1.4; }
  pre {
    background: #070d19; border: 1.5px solid #1e293b; border-radius: 14px;
    padding: 22px; font-family: "Cascadia Code", "DejaVu Sans Mono", monospace;
    font-size: 21px; line-height: 1.5; color: #e2e8f0; overflow-x: auto; white-space: pre-wrap;
  }
  .form-group { display: flex; flex-direction: column; gap: 8px; }
  label { font-family: "Cascadia Code", monospace; font-size: 21px; color: #93c5fd; font-weight: 700; }
  input {
    background: #070d19; border: 2px solid #334155; border-radius: 12px;
    padding: 14px 18px; color: #f8fafc; font-size: 23px;
    font-family: "Cascadia Code", "DejaVu Sans Mono", monospace;
  }
  input:focus { outline: none; border-color: #38bdf8; }
  .run-btn {
    background: linear-gradient(135deg, #0284c7, #2563eb); color: #fff;
    border: none; border-radius: 14px; padding: 18px 26px; font-size: 24px;
    font-weight: 800; cursor: pointer; margin-top: 6px;
  }
  .run-btn:hover { filter: brightness(1.1); }
  .badge-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .badge {
    padding: 8px 18px; border-radius: 999px; font-size: 20px; font-weight: 800;
    font-family: "Cascadia Code", monospace;
  }
  .badge.ok { background: rgba(16,185,129,0.18); color: #34d399; border: 2px solid #10b981; }
  .badge.err { background: rgba(239,68,68,0.18); color: #f87171; border: 2px solid #ef4444; }
  .latency { font-size: 20px; color: #94a3b8; font-family: "Cascadia Code", monospace; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>FastMCP <span>Live Tool Explorer</span></h1>
      <p id="server-meta">Connecting to ops-mcp-server via STDIO...</p>
    </div>
    <div class="status-pill"><span class="dot"></span>STDIO Connected</div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Discovered Tools</h2>
      <div id="tool-list" style="display:flex;flex-direction:column;gap:14px;"></div>
    </div>
    <div class="card">
      <h2>Auto-Generated JSON Schema</h2>
      <pre id="schema-box">Loading tools/list schema...</pre>
    </div>
    <div class="card">
      <h2>Live tools/call Runner</h2>
      <div id="arg-form" style="display:flex;flex-direction:column;gap:16px;"></div>
      <button class="run-btn" id="run-btn" onclick="runSelectedTool()">Run Tool via MCP</button>
      <div class="badge-row">
        <span id="res-badge" class="badge ok">READY</span>
        <span id="res-latency" class="latency"></span>
      </div>
      <pre id="result-box">Click "Run Tool via MCP" to execute over STDIO.</pre>
    </div>
  </div>
<script>
let TOOLS = [];
let CURRENT = null;

async function init() {
  const res = await fetch('/api/tools');
  const data = await res.json();
  TOOLS = data.tools;
  document.getElementById('server-meta').textContent =
    data.server_name + '  |  Protocol ' + data.protocol_version + '  |  ' + TOOLS.length + ' tools discovered';
  const list = document.getElementById('tool-list');
  list.innerHTML = '';
  TOOLS.forEach((t, idx) => {
    const btn = document.createElement('button');
    btn.className = 'tool-btn';
    btn.id = 'tool-btn-' + t.name;
    btn.innerHTML = '<div class="tool-name">' + t.name + '</div><div class="tool-desc">' + t.description + '</div>';
    btn.onclick = () => selectTool(t.name);
    list.appendChild(btn);
  });
  if (TOOLS.length) selectTool(TOOLS[0].name);
}

function selectTool(name) {
  CURRENT = TOOLS.find(t => t.name === name);
  document.querySelectorAll('.tool-btn').forEach(b => b.classList.remove('active'));
  const activeBtn = document.getElementById('tool-btn-' + name);
  if (activeBtn) activeBtn.classList.add('active');
  document.getElementById('schema-box').textContent = JSON.stringify(CURRENT.inputSchema, null, 2);

  const form = document.getElementById('arg-form');
  form.innerHTML = '';
  const props = CURRENT.inputSchema.properties || {};
  const required = CURRENT.inputSchema.required || [];
  Object.entries(props).forEach(([k, v]) => {
    const grp = document.createElement('div');
    grp.className = 'form-group';
    const reqMark = required.includes(k) ? ' *required' : ' (optional)';
    const defVal = v.default !== undefined ? v.default : (k === 'downtime_minutes' ? '18.5' : '');
    grp.innerHTML =
      '<label for="arg-' + k + '">' + k + ' : ' + (v.type || 'any') + reqMark + '</label>' +
      '<input id="arg-' + k + '" data-type="' + (v.type || 'string') + '" value="' + defVal + '" />';
    form.appendChild(grp);
  });
}

async function runSelectedTool() {
  if (!CURRENT) return;
  const props = CURRENT.inputSchema.properties || {};
  const args = {};
  Object.entries(props).forEach(([k, v]) => {
    const el = document.getElementById('arg-' + k);
    if (!el) return;
    const raw = el.value.trim();
    if (v.type === 'integer') args[k] = parseInt(raw, 10);
    else if (v.type === 'number') args[k] = parseFloat(raw);
    else args[k] = raw;
  });
  document.getElementById('result-box').textContent = 'Executing tools/call over STDIO...';
  const res = await fetch('/api/call', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({name: CURRENT.name, arguments: args})
  });
  const data = await res.json();
  const badge = document.getElementById('res-badge');
  if (data.isError) {
    badge.className = 'badge err';
    badge.textContent = 'isError: true (Validation Error)';
  } else {
    badge.className = 'badge ok';
    badge.textContent = 'isError: false (OK)';
  }
  document.getElementById('res-latency').textContent = data.latency_ms + ' ms';
  document.getElementById('result-box').textContent =
    typeof data.output === 'string' ? data.output : JSON.stringify(data.output, null, 2);
}

init();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj: dict, code: int = 200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/tools":
            self._send_json(asyncio.run(mcp_list_tools()))
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path == "/api/call":
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            self._send_json(asyncio.run(mcp_call_tool(payload["name"], payload.get("arguments", {}))))
        else:
            self._send_json({"error": "not found"}, 404)


if __name__ == "__main__":
    ThreadingHTTPServer.allow_reuse_address = True
    srv = ThreadingHTTPServer(("127.0.0.1", 8795), Handler)
    print("FastMCP Live Tool Explorer running at http://127.0.0.1:8795", flush=True)
    srv.serve_forever()
