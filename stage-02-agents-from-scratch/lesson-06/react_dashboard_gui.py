"""Lesson 6: Interactive ReAct Agent Loop Visualizer GUI
Serves a clean browser dashboard at http://127.0.0.1:8766
Emmanuel Corels Academy — Agentic AI Engineer Course
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from react_agent import DEFAULT_PROMPT, TRACE_PATH, run_react_agent

HOST = "127.0.0.1"
PORT = 8766

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>ReAct Agent Loop Visualizer — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #0B1120;
    --panel: #111827;
    --card: #162033;
    --border: #26354D;
    --text: #F1F5F9;
    --muted: #94A3B8;
    --cyan: #38BDF8;
    --emerald: #10B981;
    --amber: #F59E0B;
    --rose: #F43F5E;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #13223F 0%, var(--bg) 55%);
    color: var(--text);
    font-family: "DejaVu Sans", "Inter", system-ui, sans-serif;
    min-height: 100vh;
    padding: 44px 64px 56px 64px;
  }
  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 34px;
    padding-bottom: 26px;
    border-bottom: 2px solid var(--border);
  }
  .title-block h1 {
    font-size: 52px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #FFFFFF;
  }
  .title-block p {
    font-size: 25px;
    color: var(--cyan);
    margin-top: 8px;
    font-weight: 600;
  }
  .controls {
    display: flex;
    gap: 18px;
    align-items: center;
  }
  button {
    font-family: inherit;
    font-size: 23px;
    font-weight: 700;
    padding: 16px 28px;
    border-radius: 14px;
    border: 2px solid var(--border);
    background: var(--card);
    color: var(--text);
    cursor: pointer;
    transition: all 0.15s ease;
  }
  button:hover { border-color: var(--cyan); background: #1D2C44; }
  button.primary {
    background: linear-gradient(135deg, #0284C7, #2563EB);
    border-color: #38BDF8;
    color: #FFFFFF;
    box-shadow: 0 8px 24px rgba(56, 189, 248, 0.28);
  }
  button.running {
    background: #B45309;
    border-color: #F59E0B;
  }
  .prompt-bar {
    background: var(--panel);
    border: 2px solid var(--border);
    border-left: 8px solid var(--cyan);
    border-radius: 16px;
    padding: 22px 30px;
    margin-bottom: 30px;
    display: flex;
    align-items: center;
    gap: 22px;
  }
  .prompt-label {
    font-size: 20px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--cyan);
    white-space: nowrap;
  }
  .prompt-text {
    font-size: 25px;
    color: #E2E8F0;
    line-height: 1.4;
  }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 24px;
    margin-bottom: 34px;
  }
  .kpi {
    background: var(--panel);
    border: 2px solid var(--border);
    border-radius: 18px;
    padding: 24px 28px;
  }
  .kpi-label {
    font-size: 19px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
  }
  .kpi-val {
    font-size: 46px;
    font-weight: 800;
    margin-top: 10px;
    color: #FFFFFF;
  }
  .kpi-sub {
    font-size: 20px;
    color: var(--muted);
    margin-top: 6px;
  }
  .kpi.ok .kpi-val { color: var(--emerald); }
  .kpi.warn .kpi-val { color: var(--amber); }
  .kpi.info .kpi-val { color: var(--cyan); }
  .workspace {
    display: grid;
    grid-template-columns: 42% 58%;
    gap: 32px;
    align-items: start;
  }
  .col-title {
    font-size: 28px;
    font-weight: 800;
    color: #FFFFFF;
    margin-bottom: 20px;
  }
  .timeline {
    display: flex;
    flex-direction: column;
    gap: 20px;
  }
  .step-card {
    background: var(--panel);
    border: 2px solid var(--border);
    border-radius: 18px;
    padding: 24px 26px;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .step-card.active {
    background: #17253D;
    border-color: var(--cyan);
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.25);
  }
  .step-card.err-card.active {
    border-color: var(--rose);
    box-shadow: 0 0 0 3px rgba(244, 63, 94, 0.25);
  }
  .step-card.recover-card.active {
    border-color: var(--amber);
    box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.25);
  }
  .step-card.final-card.active {
    border-color: var(--emerald);
    box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.25);
  }
  .step-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
  }
  .step-num {
    font-size: 24px;
    font-weight: 800;
    color: #FFFFFF;
  }
  .pill {
    font-size: 18px;
    font-weight: 800;
    padding: 6px 16px;
    border-radius: 999px;
    letter-spacing: 0.04em;
  }
  .pill.err { background: rgba(244, 63, 94, 0.2); color: #FDA4AF; border: 1px solid var(--rose); }
  .pill.recover { background: rgba(245, 158, 11, 0.2); color: #FDE68A; border: 1px solid var(--amber); }
  .pill.ok { background: rgba(56, 189, 248, 0.2); color: #BAE6FD; border: 1px solid var(--cyan); }
  .pill.final { background: rgba(16, 185, 129, 0.2); color: #A7F3D0; border: 1px solid var(--emerald); }
  .step-fn {
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 22px;
    color: #CBD5E1;
    margin-bottom: 10px;
    word-break: break-word;
  }
  .step-meta {
    font-size: 19px;
    color: var(--muted);
  }
  .inspector {
    background: var(--panel);
    border: 2px solid var(--border);
    border-radius: 22px;
    padding: 34px 38px;
    min-height: 920px;
  }
  .insp-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 24px;
    padding-bottom: 20px;
    border-bottom: 2px solid var(--border);
  }
  .insp-title {
    font-size: 36px;
    font-weight: 800;
    color: #FFFFFF;
  }
  .callout {
    border-radius: 16px;
    padding: 22px 26px;
    margin-bottom: 26px;
    font-size: 24px;
    line-height: 1.5;
    font-weight: 600;
  }
  .callout.err { background: rgba(244, 63, 94, 0.14); border: 2px solid var(--rose); color: #FFE4E6; }
  .callout.recover { background: rgba(245, 158, 11, 0.14); border: 2px solid var(--amber); color: #FEF3C7; }
  .callout.ok { background: rgba(56, 189, 248, 0.14); border: 2px solid var(--cyan); color: #E0F2FE; }
  .callout.final { background: rgba(16, 185, 129, 0.14); border: 2px solid var(--emerald); color: #D1FAE5; }
  .sec-label {
    font-size: 21px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--cyan);
    margin: 22px 0 12px 0;
  }
  pre {
    background: #070C17;
    border: 2px solid #223047;
    border-radius: 14px;
    padding: 22px 26px;
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 23px;
    line-height: 1.5;
    color: #E2E8F0;
    white-space: pre-wrap;
    word-break: break-word;
  }
  .final-box {
    background: #071A15;
    border: 2px solid var(--emerald);
    border-radius: 16px;
    padding: 28px 32px;
    font-size: 28px;
    line-height: 1.55;
    color: #ECFDF5;
    white-space: pre-wrap;
  }
</style>
</head>
<body>
  <div class="header">
    <div class="title-block">
      <h1>ReAct Agent Loop Visualizer</h1>
      <p>Emmanuel Corels Academy &middot; Reason &rarr; Act &rarr; Observe &rarr; Self-Correct</p>
    </div>
    <div class="controls">
      <button id="btn-prev" onclick="selectStep(activeIdx - 1)">&larr; Prev Step</button>
      <button id="btn-next" onclick="selectStep(activeIdx + 1)">Next Step &rarr;</button>
      <button id="btn-run" class="primary" onclick="runLiveAgent()">&#9654; Run Live ReAct Agent</button>
    </div>
  </div>

  <div class="prompt-bar">
    <div class="prompt-label">User Prompt</div>
    <div class="prompt-text" id="prompt-text">Loading trace...</div>
  </div>

  <div class="kpi-grid">
    <div class="kpi info">
      <div class="kpi-label">Steps Used</div>
      <div class="kpi-val" id="kpi-steps">-</div>
      <div class="kpi-sub">Safety ceiling: MAX_STEPS = 6</div>
    </div>
    <div class="kpi warn">
      <div class="kpi-label">Self-Corrections</div>
      <div class="kpi-val" id="kpi-recover">-</div>
      <div class="kpi-sub">Recovered automatically from tool error</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Total Tokens</div>
      <div class="kpi-val" id="kpi-tokens">-</div>
      <div class="kpi-sub" id="kpi-latency">-</div>
    </div>
    <div class="kpi ok">
      <div class="kpi-label">Loop Status</div>
      <div class="kpi-val" id="kpi-status">-</div>
      <div class="kpi-sub" id="kpi-model">-</div>
    </div>
  </div>

  <div class="workspace">
    <div>
      <div class="col-title">Step-by-Step ReAct Timeline</div>
      <div class="timeline" id="timeline"></div>
    </div>
    <div>
      <div class="col-title">Active Step Inspector</div>
      <div class="inspector" id="inspector"></div>
    </div>
  </div>

<script>
let trace = null;
let activeIdx = 0;

async function loadTrace() {
  const res = await fetch("/api/trace");
  trace = await res.json();
  renderAll();
}

function stepStyle(s) {
  if (s.phase === "FINAL_ANSWER") return { cls: "final", cardCls: "final-card", label: "FINAL ANSWER" };
  if (s.phase === "SELF_CORRECT") return { cls: "recover", cardCls: "recover-card", label: "SELF-CORRECT" };
  if (s.had_error) return { cls: "err", cardCls: "err-card", label: "ACT → ERROR" };
  return { cls: "ok", cardCls: "ok-card", label: "ACT → OBSERVE" };
}

function renderAll() {
  if (!trace) return;
  document.getElementById("prompt-text").textContent = trace.prompt;
  document.getElementById("kpi-steps").textContent = trace.steps_used + " / " + trace.max_steps;
  document.getElementById("kpi-recover").textContent = String(trace.self_corrections);
  document.getElementById("kpi-tokens").textContent = trace.total_tokens.toLocaleString();
  document.getElementById("kpi-latency").textContent = "End-to-end: " + trace.total_latency_ms + " ms";
  document.getElementById("kpi-status").textContent = trace.status;
  document.getElementById("kpi-model").textContent = "Model: " + trace.model;

  const tl = document.getElementById("timeline");
  tl.innerHTML = "";
  trace.steps.forEach((s, idx) => {
    const st = stepStyle(s);
    const fnLine = s.phase === "FINAL_ANSWER"
      ? 'finish_reason = "stop" (Grounded Answer)'
      : s.tool_calls.map(tc => tc.name + "(" + JSON.stringify(tc.arguments) + ")").join(", ");
    const div = document.createElement("div");
    div.className = "step-card " + st.cardCls + (idx === activeIdx ? " active" : "");
    div.id = "step-card-" + (idx + 1);
    div.onclick = () => selectStep(idx);
    div.innerHTML =
      '<div class="step-top">' +
        '<span class="step-num">Step ' + s.step + ' of ' + trace.max_steps + '</span>' +
        '<span class="pill ' + st.cls + '">' + st.label + '</span>' +
      '</div>' +
      '<div class="step-fn">' + fnLine + '</div>' +
      '<div class="step-meta">' + s.latency_ms + ' ms &middot; ' + s.tokens + ' tokens &middot; finish_reason: ' + s.finish_reason + '</div>';
    tl.appendChild(div);
  });

  renderInspector();
}

function renderInspector() {
  const s = trace.steps[activeIdx];
  const st = stepStyle(s);
  const box = document.getElementById("inspector");

  if (s.phase === "FINAL_ANSWER") {
    box.innerHTML =
      '<div class="insp-header">' +
        '<div class="insp-title">Step ' + s.step + ': Grounded Final Answer</div>' +
        '<span class="pill final">STOP CONDITION MET</span>' +
      '</div>' +
      '<div class="callout final">' +
        'The model has every verified fact it needs (real order ID ORD-4821, 12 days since purchase, 14-Day Full Refund policy, $149.00). It sets finish_reason = "stop" and exits the while loop cleanly.' +
      '</div>' +
      '<div class="sec-label">Verified Assistant Response</div>' +
      '<div class="final-box">' + s.final_answer + '</div>' +
      '<div class="sec-label">Turn Telemetry</div>' +
      '<pre>' + JSON.stringify({ step: s.step, finish_reason: s.finish_reason, latency_ms: s.latency_ms, tokens: s.tokens }, null, 2) + '</pre>';
    return;
  }

  const tc = s.tool_calls[0];
  let explanation = "";
  if (s.had_error) {
    explanation = "The agent acted on Maya Lin's guessed ID (ORD-999). Instead of crashing Python, get_order_details returned a structured JSON error + recovery hint as a role='tool' observation.";
  } else if (s.phase === "SELF_CORRECT") {
    explanation = "SELF-CORRECTION IN ACTION: Reading the Step 1 error hint, the agent pivoted automatically to search_orders_by_customer('Maya Lin') and discovered her real keyboard order: ORD-4821 (12 days ago).";
  } else {
    explanation = "Now armed with the verified order ID (ORD-4821) and age (12 days), the agent calls calculate_refund to compute the exact policy-checked refund amount without doing mental math.";
  }

  box.innerHTML =
    '<div class="insp-header">' +
      '<div class="insp-title">Step ' + s.step + ': ' + tc.name + '</div>' +
      '<span class="pill ' + st.cls + '">' + st.label + '</span>' +
    '</div>' +
    '<div class="callout ' + st.cls + '">' + explanation + '</div>' +
    '<div class="sec-label">1. ACT &mdash; Structured Tool Call (JSON Arguments)</div>' +
    '<pre>' + JSON.stringify({ tool_call_id: tc.id, function: tc.name, arguments: tc.arguments }, null, 2) + '</pre>' +
    '<div class="sec-label">2. OBSERVE &mdash; Tool Result Returned to messages[] (role = "tool")</div>' +
    '<pre>' + JSON.stringify(tc.observation, null, 2) + '</pre>';
}

function selectStep(idx) {
  if (!trace) return;
  activeIdx = Math.max(0, Math.min(trace.steps.length - 1, idx));
  renderAll();
}

async function runLiveAgent() {
  const btn = document.getElementById("btn-run");
  btn.textContent = "Running ReAct Loop...";
  btn.classList.add("running");
  btn.disabled = true;
  try {
    const res = await fetch("/api/run", { method: "POST" });
    trace = await res.json();
    activeIdx = 0;
    renderAll();
  } finally {
    btn.innerHTML = "&#9654; Run Live ReAct Agent";
    btn.classList.remove("running");
    btn.disabled = false;
  }
}

document.addEventListener("keydown", (e) => {
  if (e.key === "ArrowRight") selectStep(activeIdx + 1);
  if (e.key === "ArrowLeft") selectStep(activeIdx - 1);
  if (["1","2","3","4","5","6"].includes(e.key)) selectStep(parseInt(e.key, 10) - 1);
  if (e.key === "r" || e.key === "R") runLiveAgent();
});

loadTrace();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, data: dict, status: int = 200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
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
        if self.path == "/api/trace":
            if TRACE_PATH.exists():
                self._send_json(json.loads(TRACE_PATH.read_text()))
            else:
                self._send_json(run_react_agent(DEFAULT_PROMPT, verbose=False))
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        if self.path == "/api/run":
            trace = run_react_agent(DEFAULT_PROMPT, verbose=False)
            self._send_json(trace)
            return
        self.send_response(404)
        self.end_headers()


if __name__ == "__main__":
    print(f"ReAct Agent Loop Visualizer running at http://{HOST}:{PORT}", flush=True)
    HTTPServer((HOST, PORT), Handler).serve_forever()
