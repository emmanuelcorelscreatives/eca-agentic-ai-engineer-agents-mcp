#!/usr/bin/env python3
"""Live Multi-Tool Safety & Audit Inspector GUI (:8767) + Mock Health API (:8768)."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

from safe_tools import AUDIT_LOG, run_blocked_probes
from multi_tool_agent import REPORT_PATH, run_multi_tool_agent

GUI_PORT = 8767
HEALTH_PORT = 8768

MOCK_HEALTH = {
    "service": "payments-api",
    "status": "degraded",
    "p95_latency_ms": 842,
    "error_rate_pct": 4.7,
    "active_nodes": 3,
    "region": "us-east-1",
}


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/health"):
            body = json.dumps(MOCK_HEALTH).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, fmt, *args):
        return


def read_audit_entries() -> list[dict]:
    if not AUDIT_LOG.exists():
        return []
    entries = []
    for line in AUDIT_LOG.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return entries


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Multi-Tool Safety & Audit Inspector — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #080d18; --panel: #10182b; --border: #22304d;
    --text: #eef4ff; --muted: #93a7cc; --cyan: #38bdf8;
    --green: #22c55e; --red: #ef4444; --amber: #f59e0b;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: radial-gradient(circle at top right, #13213e, var(--bg) 55%);
    color: var(--text); padding: 36px 48px; min-height: 100vh;
  }
  .topbar {
    display: flex; justify-content: space-between; align-items: center;
    margin-bottom: 28px; border-bottom: 1px solid var(--border); padding-bottom: 20px;
  }
  .title h1 { font-size: 40px; font-weight: 800; letter-spacing: -0.5px; }
  .title p { font-size: 20px; color: var(--muted); margin-top: 6px; }
  .actions { display: flex; gap: 16px; }
  button {
    font-size: 20px; font-weight: 700; padding: 16px 26px; border-radius: 12px;
    border: none; cursor: pointer; transition: transform 0.12s, opacity 0.15s;
  }
  button:active { transform: scale(0.98); }
  button:disabled { opacity: 0.6; cursor: wait; }
  .btn-probe { background: linear-gradient(135deg, #ef4444, #b91c1c); color: #fff; }
  .btn-agent { background: linear-gradient(135deg, #0ea5e9, #2563eb); color: #fff; }
  .cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin-bottom: 28px; }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
    padding: 22px 24px; box-shadow: 0 10px 28px rgba(0,0,0,0.28);
  }
  .card-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
  .card-title { font-size: 22px; font-weight: 800; color: var(--cyan); }
  .card-rule { font-size: 17px; color: var(--muted); line-height: 1.4; margin-bottom: 14px; }
  .counts { display: flex; gap: 14px; font-size: 18px; font-weight: 700; }
  .ok-pill { background: rgba(34,197,94,0.16); color: #4ade80; padding: 5px 12px; border-radius: 999px; }
  .blk-pill { background: rgba(239,68,68,0.18); color: #f87171; padding: 5px 12px; border-radius: 999px; }
  .grid-main { display: grid; grid-template-columns: 1.55fr 1fr; gap: 24px; }
  .panel {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
    padding: 24px; box-shadow: 0 10px 28px rgba(0,0,0,0.28);
  }
  .panel h2 { font-size: 24px; font-weight: 800; margin-bottom: 16px; display: flex; justify-content: space-between; }
  table { width: 100%; border-collapse: collapse; font-size: 17px; }
  th { text-align: left; color: var(--muted); font-weight: 700; padding: 10px 10px; border-bottom: 1px solid var(--border); }
  td { padding: 12px 10px; border-bottom: 1px solid rgba(34,48,77,0.55); vertical-align: top; }
  .badge { display: inline-block; padding: 4px 11px; border-radius: 8px; font-weight: 800; font-size: 15px; }
  .badge.ALLOWED { background: rgba(34,197,94,0.18); color: #4ade80; border: 1px solid rgba(34,197,94,0.45); }
  .badge.BLOCKED { background: rgba(239,68,68,0.20); color: #f87171; border: 1px solid rgba(239,68,68,0.5); }
  .mono { font-family: "DejaVu Sans Mono", monospace; font-size: 15px; color: #dbeafe; }
  .report-box {
    background: #091020; border: 1px solid var(--border); border-radius: 12px;
    padding: 20px; font-size: 18px; line-height: 1.55; white-space: pre-wrap; color: #e2e8f0;
    max-height: 620px; overflow-y: auto;
  }
  .status-banner { font-size: 17px; color: var(--amber); font-weight: 700; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="title">
      <h1>Multi-Tool Safety &amp; Audit Inspector</h1>
      <p>Emmanuel Corels Academy &bull; File Sandbox &bull; Shell Allowlist &bull; Read-Only SQL &bull; HTTP Allowlist</p>
    </div>
    <div class="actions">
      <button id="btnProbe" class="btn-probe" onclick="triggerProbes()">Run 4 Blocked Safety Probes</button>
      <button id="btnAgent" class="btn-agent" onclick="triggerAgent()">Run Live Multi-Tool Agent</button>
    </div>
  </div>

  <div class="cards" id="cards"></div>

  <div class="grid-main">
    <div class="panel">
      <h2><span>Live Tool Audit Trail</span><span id="statusBanner" class="status-banner">Ready</span></h2>
      <table>
        <thead>
          <tr><th>Time</th><th>Status</th><th>Tool</th><th>Payload &amp; Decision</th></tr>
        </thead>
        <tbody id="auditBody"></tbody>
      </table>
    </div>
    <div class="panel">
      <h2><span>Latest Ops Triage Brief</span><span id="turnBadge" style="color:#38bdf8;font-size:18px;"></span></h2>
      <div id="reportBox" class="report-box">Run the live multi-tool agent to inspect a fresh triage brief.</div>
    </div>
  </div>

<script>
const GUARDRAILS = [
  { tool: "read_workspace_file", title: "1. File Sandbox Jail", rule: "Resolved path locked inside ./sandbox_docs/ (blocks ../ traversal)" },
  { tool: "run_safe_command", title: "2. Shell Allowlist", rule: "Only df, uptime, ls with shell=False and timeout=5s" },
  { tool: "query_ops_db", title: "3. Read-Only SQLite", rule: "URI mode=ro + SELECT-only validation + LIMIT 20 cap" },
  { tool: "fetch_service_health", title: "4. HTTP Host Allowlist", rule: "Only http://127.0.0.1:8768/health* (blocks SSRF)" }
];

async function refreshState() {
  const res = await fetch("/api/state");
  const data = await res.json();
  const entries = data.audit || [];
  const cardsEl = document.getElementById("cards");
  cardsEl.innerHTML = GUARDRAILS.map(function(g) {
    const allowed = entries.filter(function(e) { return e.tool === g.tool && e.status === "ALLOWED"; }).length;
    const blocked = entries.filter(function(e) { return e.tool === g.tool && e.status === "BLOCKED"; }).length;
    return '<div class="card">'
      + '<div class="card-head"><div class="card-title">' + g.title + '</div></div>'
      + '<div class="card-rule">' + g.rule + '</div>'
      + '<div class="counts">'
      + '<span class="ok-pill">ALLOWED: ' + allowed + '</span>'
      + '<span class="blk-pill">BLOCKED: ' + blocked + '</span>'
      + '</div></div>';
  }).join("");

  const recent = entries.slice(-10).reverse();
  document.getElementById("auditBody").innerHTML = recent.map(function(e) {
    return '<tr>'
      + '<td class="mono">' + e.ts + '</td>'
      + '<td><span class="badge ' + e.status + '">' + e.status + '</span></td>'
      + '<td class="mono">' + e.tool + '</td>'
      + '<td><div class="mono">' + JSON.stringify(e.args) + '</div>'
      + '<div style="color:#93a7cc;margin-top:4px;">' + e.detail + '</div></td>'
      + '</tr>';
  }).join("");

  if (data.report && data.report.final_answer) {
    document.getElementById("turnBadge").textContent = data.report.steps + " turns • " + data.report.tools_used + " tools";
    document.getElementById("reportBox").textContent = data.report.final_answer;
  }
}

async function triggerProbes() {
  const btn = document.getElementById("btnProbe");
  const banner = document.getElementById("statusBanner");
  btn.disabled = true;
  banner.textContent = "Firing 4 unsafe guardrail probes...";
  await fetch("/api/probe", { method: "POST" });
  await refreshState();
  banner.textContent = "4 unsafe probes blocked cleanly!";
  btn.disabled = false;
}

async function triggerAgent() {
  const btn = document.getElementById("btnAgent");
  const banner = document.getElementById("statusBanner");
  btn.disabled = true;
  banner.textContent = "Running live xAI Grok multi-tool agent...";
  await fetch("/api/run-agent", { method: "POST" });
  await refreshState();
  banner.textContent = "Live multi-tool triage complete!";
  btn.disabled = false;
}

document.addEventListener("keydown", function(ev) {
  if (ev.key === "p" || ev.key === "P") triggerProbes();
  if (ev.key === "r" || ev.key === "R") triggerAgent();
});
refreshState();
</script>
</body>
</html>
"""


class GuiHandler(BaseHTTPRequestHandler):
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
        elif self.path == "/api/state":
            report = json.loads(REPORT_PATH.read_text(encoding="utf-8")) if REPORT_PATH.exists() else {}
            self._send_json({"audit": read_audit_entries(), "report": report})
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/api/probe":
            res = run_blocked_probes()
            self._send_json({"ok": True, "probes": res})
        elif self.path == "/api/run-agent":
            res = run_multi_tool_agent()
            self._send_json({"ok": True, "result": res})
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, fmt, *args):
        return


def main():
    health_srv = ThreadingHTTPServer(("127.0.0.1", HEALTH_PORT), HealthHandler)
    threading.Thread(target=health_srv.serve_forever, daemon=True).start()
    gui_srv = ThreadingHTTPServer(("127.0.0.1", GUI_PORT), GuiHandler)
    print(f"Mock Health API running at http://127.0.0.1:{HEALTH_PORT}/health/payments-api", flush=True)
    print(f"Safety & Audit Inspector GUI running at http://127.0.0.1:{GUI_PORT}", flush=True)
    gui_srv.serve_forever()


if __name__ == "__main__":
    main()
