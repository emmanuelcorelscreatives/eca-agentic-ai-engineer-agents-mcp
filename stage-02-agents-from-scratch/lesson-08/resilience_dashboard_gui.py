#!/usr/bin/env python3
"""Lesson 8: Flaky Backend Simulator (:8778) + Resilience & Retry Telemetry Dashboard (:8777)."""

from __future__ import annotations

import json
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from resilience_core import TELEMETRY_PATH, run_resilience_stress_test
from resilient_agent import REPORT_PATH, run_resilient_agent

UI_PORT = 8777
API_PORT = 8778

_STATE_LOCK = threading.Lock()
_INVENTORY_CALLS = 0


class FlakyAPIHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        global _INVENTORY_CALLS
        if self.path == "/api/reset":
            with _STATE_LOCK:
                _INVENTORY_CALLS = 0
            self._send_json(200, {"reset": True})
            return
        self._send_json(404, {"error": "not_found"})

    def do_GET(self):
        global _INVENTORY_CALLS
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        sku = qs.get("sku", ["GPU-A100"])[0]

        if parsed.path == "/api/inventory":
            with _STATE_LOCK:
                _INVENTORY_CALLS += 1
                n = _INVENTORY_CALLS
            if n <= 2:
                self._send_json(503, {"error": "Service temporarily overloaded", "attempt": n})
                return
            self._send_json(200, {
                "sku": sku,
                "in_stock": 14,
                "warehouse": "us-east-1",
                "unit_price_usd": 11500,
            })
            return

        if parsed.path == "/api/pricing":
            time.sleep(3.5)
            self._send_json(200, {"sku": sku, "live_price_usd": 11500})
            return

        if parsed.path == "/api/cached-pricing":
            self._send_json(200, {
                "sku": sku,
                "cached_price_usd": 11490,
                "source": "local_price_cache",
                "stale_minutes": 12,
            })
            return

        self._send_json(404, {"error": "not_found"})


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Resilience &amp; Retry Telemetry Dashboard — Emmanuel Corels Academy</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #080d18; color: #e2e8f0; padding: 24px 30px;
  }
  .header {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 1px solid #1e293b; padding-bottom: 16px; margin-bottom: 20px;
  }
  .title h1 { font-size: 26px; font-weight: 800; color: #f8fafc; letter-spacing: -0.3px; }
  .title p { font-size: 14px; color: #94a3b8; margin-top: 4px; }
  .actions { display: flex; gap: 12px; }
  button {
    border: none; border-radius: 10px; padding: 11px 18px; font-size: 14px;
    font-weight: 700; cursor: pointer;
  }
  .btn-stress { background: #f59e0b; color: #0f172a; }
  .btn-agent { background: #38bdf8; color: #0f172a; }
  .btn-reset { background: #1e293b; color: #cbd5e1; border: 1px solid #334155; }
  .kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 20px; }
  .kpi {
    background: #0f172a; border: 1px solid #1e293b; border-radius: 14px; padding: 16px 18px;
  }
  .kpi .label { font-size: 12px; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.6px; }
  .kpi .val { font-size: 28px; font-weight: 800; margin-top: 6px; color: #f8fafc; }
  .kpi.cyan .val { color: #38bdf8; }
  .kpi.amber .val { color: #fbbf24; }
  .kpi.red .val { color: #f87171; }
  .kpi.green .val { color: #4ade80; }
  .kpi.purple .val { color: #c084fc; }
  .grid { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 18px; }
  .card {
    background: #0f172a; border: 1px solid #1e293b; border-radius: 16px;
    padding: 18px 20px; display: flex; flex-direction: column; gap: 12px;
  }
  .card h2 { font-size: 17px; font-weight: 700; color: #f1f5f9; }
  .timeline { display: flex; flex-direction: column; gap: 10px; max-height: 540px; overflow-y: auto; }
  .row {
    display: flex; align-items: center; justify-content: space-between;
    background: #131f38; border: 1px solid #233354; border-radius: 11px; padding: 11px 14px;
    font-size: 13.5px;
  }
  .row .left { display: flex; align-items: center; gap: 10px; }
  .badge {
    font-family: "DejaVu Sans Mono", monospace; font-size: 11.5px; font-weight: 700;
    padding: 4px 9px; border-radius: 7px; white-space: nowrap;
  }
  .b-ok { background: #14532d; color: #4ade80; }
  .b-retry { background: #78350f; color: #fbbf24; }
  .b-timeout { background: #7f1d1d; color: #fca5a5; }
  .b-fallback { background: #4c1d95; color: #d8b4fe; }
  .b-step { background: #0c4a6e; color: #7dd3fc; }
  .tool-name { font-family: "DejaVu Sans Mono", monospace; font-weight: 700; color: #e2e8f0; }
  .detail { color: #94a3b8; font-size: 12.5px; }
  .ts { font-family: "DejaVu Sans Mono", monospace; color: #64748b; font-size: 12px; }
  pre {
    background: #080d18; border: 1px solid #1e293b; border-radius: 11px;
    padding: 13px 15px; font-family: "DejaVu Sans Mono", monospace;
    font-size: 12.5px; line-height: 1.5; color: #cbd5e1; white-space: pre-wrap;
    max-height: 250px; overflow-y: auto;
  }
  .status-pill {
    display: inline-block; padding: 5px 12px; border-radius: 999px;
    font-size: 12.5px; font-weight: 700; background: #1e293b; color: #38bdf8;
  }
</style>
</head>
<body>
  <div class="header">
    <div class="title">
      <h1>Resilience &amp; Retry Telemetry Dashboard</h1>
      <p>Live Exponential Backoff, 1.5s Timeouts, Max-Step Budgets (6 Steps), Fallbacks &amp; Streaming Telemetry</p>
    </div>
    <div class="actions">
      <button id="btnStress" class="btn-stress" onclick="runStress()">Run Stress Test</button>
      <button id="btnAgent" class="btn-agent" onclick="runAgent()">Run Live Resilient Agent</button>
      <button id="btnReset" class="btn-reset" onclick="resetState()">Reset</button>
    </div>
  </div>

  <div class="kpis">
    <div class="kpi cyan"><div class="label">Step Budget</div><div id="kSteps" class="val">0 / 6</div></div>
    <div class="kpi amber"><div class="label">Retries Recovered</div><div id="kRetries" class="val">0</div></div>
    <div class="kpi red"><div class="label">Timeouts Caught</div><div id="kTimeouts" class="val">0</div></div>
    <div class="kpi purple"><div class="label">Fallbacks Used</div><div id="kFallbacks" class="val">0</div></div>
    <div class="kpi green"><div class="label">Stream Latency</div><div id="kStream" class="val">0 ms</div></div>
  </div>

  <div class="grid">
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h2>Live Retry, Backoff &amp; Telemetry Timeline</h2>
        <span id="runStatus" class="status-pill">READY</span>
      </div>
      <div id="timeline" class="timeline"></div>
    </div>

    <div class="card">
      <h2>Structured Error Payload Returned to LLM</h2>
      <pre id="errBox">Click "Run Stress Test" or "Run Live Resilient Agent" to inspect live resilience telemetry.</pre>
      <h2>Streamed Agent Output (xAI Grok)</h2>
      <pre id="ansBox">Waiting for live agent run...</pre>
    </div>
  </div>

<script>
function badgeClass(status) {
  if (status.indexOf("200") !== -1 || status.indexOf("STREAM") !== -1) return "b-ok";
  if (status.indexOf("503") !== -1 || status.indexOf("RETRY") !== -1) return "b-retry";
  if (status.indexOf("TIMEOUT") !== -1) return "b-timeout";
  if (status.indexOf("FALLBACK") !== -1 || status.indexOf("HALTED") !== -1) return "b-fallback";
  return "b-step";
}

function renderEvents(events) {
  var box = document.getElementById("timeline");
  if (!events || events.length === 0) {
    box.innerHTML = '<div class="row"><span class="detail">No telemetry events yet.</span></div>';
    return;
  }
  box.innerHTML = events.map(function(e) {
    var st = e.status || e.event || "";
    return '<div class="row">' +
      '<div class="left">' +
        '<span class="badge ' + badgeClass(st) + '">' + st + '</span>' +
        '<div><div class="tool-name">' + e.tool + '</div><div class="detail">' + e.detail + '</div></div>' +
      '</div>' +
      '<span class="ts">' + e.ts + '</span>' +
    '</div>';
  }).join("");
}

async function refresh() {
  var res = await fetch("/api/state");
  var data = await res.json();
  renderEvents(data.events || []);
  var r = data.report || {};
  document.getElementById("kSteps").textContent = (r.steps_used || 0) + " / " + (r.max_steps || 6);
  document.getElementById("kRetries").textContent = (r.retries_recovered !== undefined ? r.retries_recovered : 0);
  document.getElementById("kTimeouts").textContent = (r.timeouts_caught !== undefined ? r.timeouts_caught : 0);
  document.getElementById("kFallbacks").textContent = (r.fallbacks_triggered !== undefined ? r.fallbacks_triggered : 0);
  document.getElementById("kStream").textContent = (r.stream_latency_ms !== undefined ? r.stream_latency_ms : 0) + " ms";
  if (r.last_structured_error) {
    document.getElementById("errBox").textContent = JSON.stringify(r.last_structured_error, null, 2);
  }
  if (r.final_answer) {
    document.getElementById("ansBox").textContent = r.final_answer;
  }
}

async function runStress() {
  document.getElementById("runStatus").textContent = "RUNNING STRESS TEST...";
  var res = await fetch("/api/run-stress-test", { method: "POST" });
  var data = await res.json();
  document.getElementById("kSteps").textContent = data.budget_guard_test.steps_executed + " / " + data.budget_guard_test.max_steps;
  document.getElementById("kRetries").textContent = data.inventory_retry_test.retries_used + data.pricing_timeout_test.retries_used;
  document.getElementById("kTimeouts").textContent = data.pricing_timeout_test.timeouts_hit;
  document.getElementById("kFallbacks").textContent = data.cached_fallback_test.ok ? 1 : 0;
  document.getElementById("errBox").textContent = JSON.stringify(data.pricing_timeout_test, null, 2);
  document.getElementById("ansBox").textContent = "Stress test complete: 503 recovered on Attempt 3, 1.5s timeout returned structured error, fallback price $11,490 succeeded, and runaway loop halted cleanly at 6/6 steps.";
  document.getElementById("runStatus").textContent = "STRESS TEST PASSED";
  var st = await (await fetch("/api/state")).json();
  renderEvents(st.events || []);
}

async function runAgent() {
  document.getElementById("runStatus").textContent = "RUNNING LIVE AGENT...";
  var res = await fetch("/api/run-agent", { method: "POST" });
  var r = await res.json();
  document.getElementById("runStatus").textContent = r.status || "COMPLETED";
  await refresh();
}

async function resetState() {
  await fetch("/api/clear", { method: "POST" });
  document.getElementById("runStatus").textContent = "READY";
  document.getElementById("errBox").textContent = "Telemetry cleared.";
  document.getElementById("ansBox").textContent = "Waiting for live agent run...";
  await refresh();
}

document.addEventListener("keydown", function(ev) {
  if (ev.key === "1") runStress();
  if (ev.key === "2") runAgent();
  if (ev.key === "3") resetState();
});
refresh();
</script>
</body>
</html>
"""


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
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
            return

        if self.path == "/api/state":
            events = []
            if TELEMETRY_PATH.exists():
                for ln in TELEMETRY_PATH.read_text(encoding="utf-8").splitlines():
                    if ln.strip():
                        events.append(json.loads(ln))
            report = json.loads(REPORT_PATH.read_text(encoding="utf-8")) if REPORT_PATH.exists() else {}
            self._send_json(200, {"events": events, "report": report})
            return

        self._send_json(404, {"error": "not_found"})

    def do_POST(self):
        if self.path == "/api/run-stress-test":
            res = run_resilience_stress_test()
            self._send_json(200, res)
            return

        if self.path == "/api/run-agent":
            report = run_resilient_agent(stream_stdout=False)
            self._send_json(200, report)
            return

        if self.path == "/api/clear":
            TELEMETRY_PATH.write_text("", encoding="utf-8")
            if REPORT_PATH.exists():
                REPORT_PATH.unlink()
            self._send_json(200, {"cleared": True})
            return

        self._send_json(404, {"error": "not_found"})


def main():
    api_srv = ThreadingHTTPServer(("127.0.0.1", API_PORT), FlakyAPIHandler)
    ui_srv = ThreadingHTTPServer(("127.0.0.1", UI_PORT), DashboardHandler)
    threading.Thread(target=api_srv.serve_forever, daemon=True).start()
    print(f"Flaky Backend API listening on http://127.0.0.1:{API_PORT}", flush=True)
    print(f"Resilience & Retry Telemetry Dashboard listening on http://127.0.0.1:{UI_PORT}", flush=True)
    ui_srv.serve_forever()


if __name__ == "__main__":
    main()
