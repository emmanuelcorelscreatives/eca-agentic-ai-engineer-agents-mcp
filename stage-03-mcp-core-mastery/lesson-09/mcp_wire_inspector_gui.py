#!/usr/bin/env python3
"""MCP Protocol & JSON-RPC 2.0 Live Wire Inspector (Local Browser GUI).
Spawns mcp_jsonrpc_server.py over real STDIO pipes and lets learners fire
JSON-RPC 2.0 frames interactively and inspect exact request/response payloads.
Emmanuel Corels Academy — Agentic AI Engineer, Lesson 9.
"""

import json
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "127.0.0.1"
PORT = 8789
SERVER_SCRIPT = Path(__file__).resolve().parent / "mcp_jsonrpc_server.py"


class StdioMCPBridge:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc = subprocess.Popen(
            [sys.executable, str(SERVER_SCRIPT)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

    def send(self, frame: dict, expect_reply: bool = True) -> dict:
        with self._lock:
            raw_req = json.dumps(frame)
            req_bytes = len(raw_req.encode("utf-8"))
            t0 = time.perf_counter()
            assert self._proc.stdin is not None and self._proc.stdout is not None
            self._proc.stdin.write(raw_req + "\n")
            self._proc.stdin.flush()
            if not expect_reply:
                return {
                    "tx": frame,
                    "tx_bytes": req_bytes,
                    "rx": None,
                    "rx_bytes": 0,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "notification": True,
                }
            raw_resp = self._proc.stdout.readline().strip()
            dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            resp = json.loads(raw_resp)
            return {
                "tx": frame,
                "tx_bytes": req_bytes,
                "rx": resp,
                "rx_bytes": len(raw_resp.encode("utf-8")),
                "latency_ms": dt_ms,
                "notification": False,
            }


BRIDGE = StdioMCPBridge()

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>MCP Protocol &amp; JSON-RPC 2.0 Live Wire Inspector — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #070B14;
    --panel: #0E1626;
    --panel-alt: #131E33;
    --border: #1E2D4A;
    --cyan: #38BDF8;
    --orange: #FB923C;
    --green: #22C55E;
    --red: #EF4444;
    --text: #F8FAFC;
    --muted: #94A3B8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 20% 0%, #101B33 0%, var(--bg) 55%);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
    padding: 26px 32px;
    min-height: 100vh;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid var(--border);
    padding-bottom: 18px;
    margin-bottom: 22px;
  }
  .brand h1 { font-size: 30px; font-weight: 800; letter-spacing: -0.4px; }
  .brand h1 span { color: var(--cyan); }
  .brand p { color: var(--muted); font-size: 16px; margin-top: 4px; }
  .pill {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    background: rgba(34, 197, 94, 0.14);
    border: 1px solid rgba(34, 197, 94, 0.45);
    color: var(--green);
    padding: 10px 18px;
    border-radius: 999px;
    font-weight: 700;
    font-size: 16px;
  }
  .dot {
    width: 10px; height: 10px; border-radius: 50%;
    background: var(--green); box-shadow: 0 0 10px var(--green);
  }
  .pipeline {
    display: grid;
    grid-template-columns: 1fr auto 1fr auto 1fr auto 1fr;
    align-items: center;
    gap: 14px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 18px 22px;
    margin-bottom: 22px;
  }
  .stage {
    background: var(--panel-alt);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px 16px;
    text-align: center;
    transition: border-color 0.2s, box-shadow 0.2s;
  }
  .stage.active {
    border-color: var(--cyan);
    box-shadow: 0 0 18px rgba(56, 189, 248, 0.25);
  }
  .stage .title { font-size: 18px; font-weight: 700; color: var(--text); }
  .stage .sub { font-size: 14px; color: var(--muted); margin-top: 3px; font-family: ui-monospace, monospace; }
  .arrow { font-size: 24px; color: var(--cyan); font-weight: 800; }
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    margin-bottom: 22px;
  }
  button {
    background: var(--panel-alt);
    color: var(--text);
    border: 1px solid #2A3F66;
    border-radius: 12px;
    padding: 14px 22px;
    font-size: 17px;
    font-weight: 700;
    cursor: pointer;
    transition: transform 0.12s, border-color 0.15s, background 0.15s;
  }
  button:hover { border-color: var(--cyan); background: #182742; transform: translateY(-1px); }
  button.primary { border-color: var(--cyan); background: rgba(56, 189, 248, 0.16); color: #E0F2FE; }
  button.orange { border-color: var(--orange); background: rgba(251, 146, 60, 0.16); color: #FFEDD5; }
  button.green { border-color: var(--green); background: rgba(34, 197, 94, 0.16); color: #DCFCE7; }
  button.red { border-color: var(--red); background: rgba(239, 68, 68, 0.16); color: #FEE2E2; }
  .grid {
    display: grid;
    grid-template-columns: 1.65fr 1fr;
    gap: 22px;
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 20px 22px;
  }
  .card h2 {
    font-size: 20px;
    font-weight: 800;
    margin-bottom: 14px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .badge {
    font-size: 13px;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 8px;
    background: rgba(56, 189, 248, 0.14);
    color: var(--cyan);
    font-family: ui-monospace, monospace;
  }
  .frames {
    display: flex;
    flex-direction: column;
    gap: 14px;
    max-height: 540px;
    overflow-y: auto;
  }
  .frame {
    background: #09101E;
    border: 1px solid var(--border);
    border-left: 4px solid var(--cyan);
    border-radius: 10px;
    padding: 14px 16px;
  }
  .frame.err { border-left-color: var(--red); }
  .frame.ok { border-left-color: var(--green); }
  .frame-head {
    display: flex;
    justify-content: space-between;
    font-size: 15px;
    font-weight: 700;
    margin-bottom: 8px;
    color: var(--muted);
  }
  .frame-head .m { color: var(--text); font-family: ui-monospace, monospace; font-size: 16px; }
  pre {
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 14px;
    line-height: 1.45;
    white-space: pre-wrap;
    word-break: break-word;
    color: #E2E8F0;
  }
  .tx-tag { color: var(--cyan); font-weight: 700; }
  .rx-tag { color: var(--green); font-weight: 700; }
  .err-tag { color: var(--red); font-weight: 700; }
  .cap-list { display: flex; flex-direction: column; gap: 14px; }
  .cap-box {
    background: var(--panel-alt);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px 16px;
  }
  .cap-box h3 { font-size: 16px; color: var(--cyan); margin-bottom: 6px; }
  .cap-box p { font-size: 15px; color: #CBD5E1; font-family: ui-monospace, monospace; line-height: 1.5; }
  .metrics {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
    margin-bottom: 16px;
  }
  .metric {
    background: var(--panel-alt);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 12px 14px;
    text-align: center;
  }
  .metric .v { font-size: 24px; font-weight: 800; color: var(--cyan); font-family: ui-monospace, monospace; }
  .metric .k { font-size: 13px; color: var(--muted); margin-top: 2px; }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>MCP Protocol &amp; <span>JSON-RPC 2.0</span> Live Wire Inspector</h1>
      <p>Emmanuel Corels Academy &bull; Real STDIO Transport Bridge to <code>eca-ops-mcp-server</code></p>
    </div>
    <div class="pill"><span class="dot"></span>STDIO Server Connected (v1.0.0)</div>
  </header>

  <section class="pipeline">
    <div class="stage" id="st-host"><div class="title">MCP Host</div><div class="sub">Browser Inspector UI</div></div>
    <div class="arrow">&rarr;</div>
    <div class="stage" id="st-client"><div class="title">MCP Client</div><div class="sub">JSON-RPC 2.0 Session</div></div>
    <div class="arrow">&rarr;</div>
    <div class="stage" id="st-transport"><div class="title">STDIO Transport</div><div class="sub">stdin / stdout pipes</div></div>
    <div class="arrow">&rarr;</div>
    <div class="stage" id="st-server"><div class="title">MCP Server</div><div class="sub">eca-ops-mcp-server</div></div>
  </section>

  <section class="controls">
    <button id="btn-init" class="primary" onclick="runStep('init')">1. initialize (id: 1)</button>
    <button id="btn-tools" class="orange" onclick="runStep('tools')">2. tools/list (id: 2)</button>
    <button id="btn-call" class="green" onclick="runStep('call')">3. tools/call: payments-api (id: 3)</button>
    <button id="btn-res" class="primary" onclick="runStep('resources')">4. resources/list (id: 4)</button>
    <button id="btn-err" class="red" onclick="runStep('error')">5. Invalid Method (-32601)</button>
  </section>

  <section class="grid">
    <div class="card">
      <h2>Live JSON-RPC 2.0 Wire Frames <span class="badge" id="frame-count">0 frames</span></h2>
      <div class="frames" id="frames">
        <div class="frame">
          <div class="frame-head"><span class="m">Ready to trace MCP traffic</span><span>STDIO Pipe Open</span></div>
          <pre>Click "1. initialize" above to start the live JSON-RPC 2.0 capability handshake with eca-ops-mcp-server.</pre>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>Discovered Server State <span class="badge" id="proto-ver">uninitialized</span></h2>
      <div class="metrics">
        <div class="metric"><div class="v" id="m-frames">0</div><div class="k">RPC Calls</div></div>
        <div class="metric"><div class="v" id="m-bytes">0 B</div><div class="k">Total Wire Bytes</div></div>
        <div class="metric"><div class="v" id="m-lat">--</div><div class="k">Last Round-Trip</div></div>
      </div>
      <div class="cap-list">
        <div class="cap-box">
          <h3>Server Capabilities</h3>
          <p id="cap-server">Waiting for initialize handshake...</p>
        </div>
        <div class="cap-box">
          <h3>Discovered Tools (Model-Controlled)</h3>
          <p id="cap-tools">Run tools/list to inspect schemas...</p>
        </div>
        <div class="cap-box">
          <h3>Latest Tool Result / Resource</h3>
          <p id="cap-result">No tool call executed yet.</p>
        </div>
      </div>
    </div>
  </section>

<script>
let rpcCount = 0;
let totalBytes = 0;
let firstFrame = true;

function pulseStages() {
  const ids = ['st-host', 'st-client', 'st-transport', 'st-server'];
  ids.forEach((id, idx) => {
    setTimeout(() => document.getElementById(id).classList.add('active'), idx * 70);
    setTimeout(() => document.getElementById(id).classList.remove('active'), 650 + idx * 70);
  });
}

async function runStep(step) {
  pulseStages();
  let payload = null;
  if (step === 'init') {
    payload = {
      jsonrpc: "2.0", id: 1, method: "initialize",
      params: { protocolVersion: "2024-11-05", clientInfo: { name: "eca-wire-inspector", version: "1.0.0" }, capabilities: {} }
    };
  } else if (step === 'tools') {
    payload = { jsonrpc: "2.0", id: 2, method: "tools/list" };
  } else if (step === 'call') {
    payload = { jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "get_service_status", arguments: { service: "payments-api" } } };
  } else if (step === 'resources') {
    payload = { jsonrpc: "2.0", id: 4, method: "resources/list" };
  } else if (step === 'error') {
    payload = { jsonrpc: "2.0", id: 5, method: "tools/nonexistent" };
  }

  const res = await fetch('/api/rpc', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ frame: payload, expect_reply: true })
  });
  const data = await res.json();

  if (firstFrame) {
    document.getElementById('frames').innerHTML = '';
    firstFrame = false;
  }
  rpcCount += 1;
  totalBytes += data.tx_bytes + data.rx_bytes;
  document.getElementById('frame-count').textContent = rpcCount + ' frame' + (rpcCount === 1 ? '' : 's');
  document.getElementById('m-frames').textContent = String(rpcCount);
  document.getElementById('m-bytes').textContent = totalBytes + ' B';
  document.getElementById('m-lat').textContent = data.latency_ms.toFixed(2) + ' ms';

  const isErr = data.rx && data.rx.error;
  const el = document.createElement('div');
  el.className = 'frame ' + (isErr ? 'err' : 'ok');
  el.innerHTML =
    '<div class="frame-head">' +
      '<span class="m">id: ' + payload.id + ' &bull; ' + payload.method + '</span>' +
      '<span>TX ' + data.tx_bytes + ' B &rarr; RX ' + data.rx_bytes + ' B &bull; ' + data.latency_ms.toFixed(2) + ' ms</span>' +
    '</div>' +
    '<pre><span class="tx-tag">--&gt; TX:</span> ' + JSON.stringify(data.tx) + '\n' +
    '<span class="' + (isErr ? 'err-tag' : 'rx-tag') + '">&lt;-- RX:</span> ' + JSON.stringify(data.rx) + '</pre>';
  const container = document.getElementById('frames');
  container.prepend(el);

  if (step === 'init' && data.rx && data.rx.result) {
    const r = data.rx.result;
    document.getElementById('proto-ver').textContent = 'MCP ' + r.protocolVersion;
    document.getElementById('cap-server').textContent =
      r.serverInfo.name + ' v' + r.serverInfo.version + ' | primitives: tools, resources, prompts';
  }
  if (step === 'tools' && data.rx && data.rx.result) {
    const names = data.rx.result.tools.map(t => t.name + '(' + Object.keys(t.inputSchema.properties).join(', ') + ')');
    document.getElementById('cap-tools').textContent = names.join('  |  ');
  }
  if (step === 'call' && data.rx && data.rx.result) {
    document.getElementById('cap-result').textContent = data.rx.result.content[0].text;
  }
  if (step === 'resources' && data.rx && data.rx.result) {
    const r0 = data.rx.result.resources[0];
    document.getElementById('cap-result').textContent = r0.uri + ' (' + r0.mimeType + ') — ' + r0.name;
  }
  if (step === 'error' && data.rx && data.rx.error) {
    document.getElementById('cap-result').textContent =
      'JSON-RPC Error ' + data.rx.error.code + ': ' + data.rx.error.message;
  }
}
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        pass

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:
        if self.path == "/api/rpc":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            req = json.loads(raw.decode("utf-8"))
            res = BRIDGE.send(req["frame"], expect_reply=bool(req.get("expect_reply", True)))
            body = json.dumps(res).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()


if __name__ == "__main__":
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"MCP Wire Inspector listening on http://{HOST}:{PORT}", flush=True)
    srv.serve_forever()
