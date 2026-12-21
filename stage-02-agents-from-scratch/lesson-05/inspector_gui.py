"""Lesson 5: Live Browser-Based Tool-Call Inspector GUI (http://127.0.0.1:8765)."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tool_calling_basics import MODEL, TOOLS, TRACE_PATH, run_tool_handshake

HOST = "127.0.0.1"
PORT = 8765

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Tool-Call Inspector — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #0b1120;
    --panel: #111c33;
    --panel-alt: #162340;
    --border: #25385c;
    --cyan: #38bdf8;
    --emerald: #34d399;
    --amber: #fbbf24;
    --violet: #a78bfa;
    --text: #f8fafc;
    --muted: #94a3b8;
    --code-bg: #080d19;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: "DejaVu Sans", system-ui, -apple-system, sans-serif;
    font-size: 26px;
    line-height: 1.45;
    min-height: 100vh;
    overflow-x: hidden;
  }
  .topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 36px 72px;
    background: #0d1629;
    border-bottom: 3px solid var(--border);
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 24px;
  }
  .brand-dot {
    width: 26px;
    height: 26px;
    border-radius: 50%;
    background: var(--cyan);
    box-shadow: 0 0 24px rgba(56, 189, 248, 0.7);
  }
  .brand h1 {
    font-size: 46px;
    font-weight: 800;
    letter-spacing: -0.5px;
  }
  .brand span {
    color: var(--muted);
    font-size: 28px;
    font-weight: 500;
    margin-left: 16px;
  }
  .tabs {
    display: flex;
    gap: 20px;
  }
  .tab-btn {
    padding: 18px 38px;
    font-size: 28px;
    font-weight: 700;
    border-radius: 16px;
    border: 3px solid var(--border);
    background: var(--panel);
    color: var(--muted);
    cursor: pointer;
    transition: all 0.2s ease;
  }
  .tab-btn.active {
    background: rgba(56, 189, 248, 0.16);
    border-color: var(--cyan);
    color: var(--text);
  }
  .main {
    padding: 48px 72px 80px 72px;
    max-width: 3720px;
    margin: 0 auto;
  }
  .view { display: none; }
  .view.active { display: block; }

  /* Schema Explorer */
  .schema-grid {
    display: grid;
    grid-template-columns: 1120px 1fr;
    gap: 48px;
    align-items: start;
  }
  .tool-list {
    display: flex;
    flex-direction: column;
    gap: 32px;
  }
  .tool-card {
    background: var(--panel);
    border: 3px solid var(--border);
    border-radius: 24px;
    padding: 38px 42px;
    cursor: pointer;
    transition: all 0.2s ease;
  }
  .tool-card.selected {
    border-color: var(--cyan);
    background: var(--panel-alt);
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.22);
  }
  .tool-name {
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 38px;
    font-weight: 700;
    color: var(--cyan);
    margin-bottom: 14px;
  }
  .tool-desc {
    color: #cbd5e1;
    font-size: 28px;
    margin-bottom: 24px;
  }
  .pill-row {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
  }
  .pill {
    padding: 8px 20px;
    border-radius: 999px;
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 23px;
    font-weight: 700;
    background: rgba(52, 211, 153, 0.14);
    color: var(--emerald);
    border: 2px solid rgba(52, 211, 153, 0.45);
  }
  .pill.type-pill {
    background: rgba(167, 139, 250, 0.14);
    color: var(--violet);
    border-color: rgba(167, 139, 250, 0.45);
  }
  .detail-panel {
    background: var(--panel);
    border: 3px solid var(--border);
    border-radius: 24px;
    padding: 44px 48px;
  }
  .panel-title {
    font-size: 38px;
    font-weight: 800;
    margin-bottom: 12px;
  }
  .panel-sub {
    color: var(--muted);
    font-size: 27px;
    margin-bottom: 30px;
  }
  pre.code-box {
    background: var(--code-bg);
    border: 2px solid var(--border);
    border-radius: 18px;
    padding: 32px 36px;
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 26px;
    line-height: 1.5;
    color: #e2e8f0;
    overflow-x: auto;
    white-space: pre-wrap;
    word-break: break-word;
  }
  .dispatcher-banner {
    margin-top: 32px;
    padding: 28px 34px;
    background: rgba(52, 211, 153, 0.1);
    border: 2px solid rgba(52, 211, 153, 0.45);
    border-radius: 18px;
    font-size: 27px;
    color: #d1fae5;
  }

  /* Live Handshake Playground */
  .prompt-bar {
    display: flex;
    gap: 24px;
    align-items: stretch;
    margin-bottom: 38px;
  }
  .prompt-input {
    flex: 1;
    background: var(--panel);
    border: 3px solid var(--border);
    border-radius: 18px;
    padding: 24px 32px;
    color: var(--text);
    font-size: 29px;
    font-family: "DejaVu Sans", sans-serif;
  }
  .action-btn {
    padding: 22px 42px;
    border-radius: 18px;
    border: none;
    font-size: 29px;
    font-weight: 800;
    cursor: pointer;
    background: linear-gradient(135deg, #0ea5e9, #38bdf8);
    color: #081226;
    transition: transform 0.15s ease;
    white-space: nowrap;
  }
  .action-btn.secondary {
    background: var(--panel-alt);
    color: var(--text);
    border: 3px solid var(--border);
  }
  .action-btn:disabled { opacity: 0.6; cursor: wait; }

  .metrics-strip {
    display: flex;
    gap: 26px;
    margin-bottom: 36px;
    flex-wrap: wrap;
  }
  .metric-chip {
    background: var(--panel);
    border: 2px solid var(--border);
    border-radius: 16px;
    padding: 18px 30px;
    font-size: 26px;
  }
  .metric-chip strong {
    color: var(--cyan);
    font-family: "DejaVu Sans Mono", monospace;
    margin-left: 10px;
  }

  .stepper {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 26px;
    margin-bottom: 38px;
  }
  .step-card {
    background: var(--panel);
    border: 3px solid var(--border);
    border-radius: 20px;
    padding: 28px 30px;
    cursor: pointer;
    transition: all 0.2s ease;
  }
  .step-card.active {
    background: var(--panel-alt);
    border-color: var(--cyan);
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.24);
  }
  .step-num {
    font-size: 22px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: var(--amber);
    margin-bottom: 8px;
  }
  .step-title {
    font-size: 31px;
    font-weight: 800;
    color: var(--text);
  }
  .stage-body {
    background: var(--panel);
    border: 3px solid var(--border);
    border-radius: 24px;
    padding: 42px 48px;
    min-height: 820px;
  }
  .id-badge {
    display: inline-block;
    padding: 8px 20px;
    border-radius: 12px;
    background: rgba(251, 191, 36, 0.16);
    border: 2px solid rgba(251, 191, 36, 0.55);
    color: var(--amber);
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 25px;
    font-weight: 700;
    margin-right: 16px;
    margin-bottom: 14px;
  }
  .final-box {
    background: rgba(52, 211, 153, 0.1);
    border: 3px solid rgba(52, 211, 153, 0.5);
    border-radius: 20px;
    padding: 36px 40px;
    font-size: 31px;
    line-height: 1.55;
    color: #ecfdf5;
    margin-bottom: 28px;
    white-space: pre-wrap;
  }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <div class="brand-dot"></div>
      <h1>Tool-Call Inspector <span>Emmanuel Corels Academy</span></h1>
    </div>
    <div class="tabs">
      <button id="tab-schemas" class="tab-btn active" onclick="switchTab('schemas')">1. Tool Schema Explorer</button>
      <button id="tab-playground" class="tab-btn" onclick="switchTab('playground')">2. Live Handshake Playground</button>
    </div>
  </div>

  <div class="main">
    <!-- TAB 1: Tool Schema Explorer -->
    <div id="view-schemas" class="view active">
      <div class="schema-grid">
        <div class="tool-list" id="tool-list"></div>
        <div class="detail-panel">
          <div class="panel-title" id="schema-title">Select a Tool</div>
          <div class="panel-sub" id="schema-sub">Exact OpenAI-compatible JSON Schema sent in the tools array</div>
          <pre class="code-box" id="schema-json"></pre>
          <div class="dispatcher-banner" id="dispatcher-note"></div>
        </div>
      </div>
    </div>

    <!-- TAB 2: Live Handshake Playground -->
    <div id="view-playground" class="view">
      <div class="prompt-bar">
        <input id="prompt-input" class="prompt-input" type="text"
          value="Check the health of payments-api and estimate our monthly cost for 12000 requests per day at 850 average tokens." />
        <button id="btn-run" class="action-btn" onclick="runLiveCall()">Run Live Tool Call</button>
        <button id="btn-load" class="action-btn secondary" onclick="loadLastTrace()">Load CLI Trace</button>
      </div>

      <div class="metrics-strip" id="metrics-strip">
        <div class="metric-chip">Model<strong id="m-model">—</strong></div>
        <div class="metric-chip">Step 1 Latency<strong id="m-s1">—</strong></div>
        <div class="metric-chip">Step 4 Latency<strong id="m-s4">—</strong></div>
        <div class="metric-chip">Total Tokens<strong id="m-tok">—</strong></div>
        <div class="metric-chip">Status<strong id="m-status">Ready</strong></div>
      </div>

      <div class="stepper">
        <div id="step-btn-1" class="step-card active" onclick="selectStage(1)">
          <div class="step-num">Step 1</div>
          <div class="step-title">Prompt + Tool Schemas</div>
        </div>
        <div id="step-btn-2" class="step-card" onclick="selectStage(2)">
          <div class="step-num">Step 2</div>
          <div class="step-title">Model tool_calls JSON</div>
        </div>
        <div id="step-btn-3" class="step-card" onclick="selectStage(3)">
          <div class="step-num">Step 3</div>
          <div class="step-title">Python Dispatcher</div>
        </div>
        <div id="step-btn-4" class="step-card" onclick="selectStage(4)">
          <div class="step-num">Step 4</div>
          <div class="step-title">role: "tool" &amp; Final Answer</div>
        </div>
      </div>

      <div class="stage-body" id="stage-body">
        <div class="panel-title">Click "Load CLI Trace" or "Run Live Tool Call" to inspect the 4-step handshake.</div>
      </div>
    </div>
  </div>

<script>
let TOOLS = [];
let CURRENT_TRACE = null;
let ACTIVE_STAGE = 1;

async function init() {
  const res = await fetch('/api/tools');
  const data = await res.json();
  TOOLS = data.tools;
  document.getElementById('m-model').textContent = data.model;
  renderToolList();
  selectTool(0);
  await loadLastTrace();
}

function switchTab(name) {
  document.getElementById('tab-schemas').classList.toggle('active', name === 'schemas');
  document.getElementById('tab-playground').classList.toggle('active', name === 'playground');
  document.getElementById('view-schemas').classList.toggle('active', name === 'schemas');
  document.getElementById('view-playground').classList.toggle('active', name === 'playground');
}

function renderToolList() {
  const list = document.getElementById('tool-list');
  list.innerHTML = '';
  TOOLS.forEach((t, idx) => {
    const fn = t.function;
    const req = fn.parameters.required || [];
    const props = fn.parameters.properties || {};
    const pills = Object.keys(props).map(k =>
      `<span class="pill">${k}: ${props[k].type}${req.includes(k) ? ' (required)' : ''}</span>`
    ).join('');
    const card = document.createElement('div');
    card.id = `tool-card-${idx}`;
    card.className = 'tool-card';
    card.onclick = () => selectTool(idx);
    card.innerHTML = `
      <div class="tool-name">${fn.name}()</div>
      <div class="tool-desc">${fn.description}</div>
      <div class="pill-row">
        <span class="pill type-pill">type: "${t.type}"</span>
        ${pills}
      </div>
    `;
    list.appendChild(card);
  });
}

function selectTool(idx) {
  TOOLS.forEach((_, i) => {
    const el = document.getElementById(`tool-card-${i}`);
    if (el) el.classList.toggle('selected', i === idx);
  });
  const t = TOOLS[idx];
  const fn = t.function;
  document.getElementById('schema-title').textContent = `${fn.name} — JSON Schema Definition`;
  document.getElementById('schema-sub').textContent = fn.description;
  document.getElementById('schema-json').textContent = JSON.stringify(t, null, 2);
  document.getElementById('dispatcher-note').innerHTML =
    `<strong>Python Dispatcher Mapping:</strong> <code>TOOL_REGISTRY["${fn.name}"]</code> points directly to the local Python function <code>${fn.name}(...)</code>. The LLM never runs this code — it only returns JSON matching this schema.`;
}

async function loadLastTrace() {
  const res = await fetch('/api/last');
  if (!res.ok) return;
  CURRENT_TRACE = await res.json();
  updateMetrics('Loaded CLI Trace');
  selectStage(ACTIVE_STAGE);
}

async function runLiveCall() {
  const btn = document.getElementById('btn-run');
  const prompt = document.getElementById('prompt-input').value.trim();
  if (!prompt) return;
  btn.disabled = true;
  btn.textContent = 'Running Live Handshake...';
  document.getElementById('m-status').textContent = 'Calling xAI API...';
  try {
    const res = await fetch('/api/run', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({prompt})
    });
    CURRENT_TRACE = await res.json();
    updateMetrics('Live Call Complete');
    selectStage(2);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Run Live Tool Call';
  }
}

function updateMetrics(statusLabel) {
  if (!CURRENT_TRACE) return;
  document.getElementById('m-model').textContent = CURRENT_TRACE.model;
  document.getElementById('m-s1').textContent = `${CURRENT_TRACE.step1_request.latency_ms} ms`;
  document.getElementById('m-s4').textContent = `${CURRENT_TRACE.step4_final_response.latency_ms} ms`;
  document.getElementById('m-tok').textContent = `${CURRENT_TRACE.step4_final_response.total_tokens_both_calls} tokens`;
  document.getElementById('m-status').textContent = statusLabel;
}

function selectStage(n) {
  ACTIVE_STAGE = n;
  for (let i = 1; i <= 4; i++) {
    document.getElementById(`step-btn-${i}`).classList.toggle('active', i === n);
  }
  const body = document.getElementById('stage-body');
  if (!CURRENT_TRACE) return;

  if (n === 1) {
    body.innerHTML = `
      <div class="panel-title">Step 1: Send User Prompt + Registered Tool Schemas</div>
      <div class="panel-sub">Your application sends the user prompt alongside the TOOLS schema array with tool_choice="auto".</div>
      <pre class="code-box">${JSON.stringify({
        model: CURRENT_TRACE.model,
        user_prompt: CURRENT_TRACE.user_prompt,
        tools_sent: CURRENT_TRACE.step1_request.tools_sent,
        prompt_tokens: CURRENT_TRACE.step1_request.prompt_tokens,
        completion_tokens: CURRENT_TRACE.step1_request.completion_tokens,
        latency_ms: CURRENT_TRACE.step1_request.latency_ms
      }, null, 2)}</pre>`;
  } else if (n === 2) {
    const tcs = CURRENT_TRACE.step2_model_decision.tool_calls;
    const badges = tcs.map(tc => `<span class="id-badge">tool_call_id: ${tc.id}</span>`).join('');
    body.innerHTML = `
      <div class="panel-title">Step 2: Model Stops With finish_reason = "${CURRENT_TRACE.step2_model_decision.finish_reason}"</div>
      <div class="panel-sub">The LLM did NOT execute any code. It returned structured JSON asking your Python app to run these functions:</div>
      <div>${badges}</div>
      <pre class="code-box">${JSON.stringify(CURRENT_TRACE.step2_model_decision, null, 2)}</pre>`;
  } else if (n === 3) {
    const disp = CURRENT_TRACE.step3_dispatcher;
    const badges = disp.map(d => `<span class="id-badge">Executed: ${d.name}() [${d.tool_call_id}]</span>`).join('');
    body.innerHTML = `
      <div class="panel-title">Step 3: Python TOOL_REGISTRY Dispatcher Executes Real Functions</div>
      <div class="panel-sub">Your Python code parses the JSON arguments, calls each allowlisted function, and builds role: "tool" messages:</div>
      <div>${badges}</div>
      <pre class="code-box">${JSON.stringify(disp, null, 2)}</pre>`;
  } else if (n === 4) {
    body.innerHTML = `
      <div class="panel-title">Step 4: Grounded Final Answer From LLM (finish_reason = "${CURRENT_TRACE.step4_final_response.finish_reason}")</div>
      <div class="panel-sub">With the exact role: "tool" results appended, the LLM composes an accurate, grounded final answer:</div>
      <div class="final-box">${CURRENT_TRACE.step4_final_response.content}</div>
      <pre class="code-box">${JSON.stringify({
        step4_latency_ms: CURRENT_TRACE.step4_final_response.latency_ms,
        step4_prompt_tokens: CURRENT_TRACE.step4_final_response.prompt_tokens,
        step4_completion_tokens: CURRENT_TRACE.step4_final_response.completion_tokens,
        total_tokens_both_calls: CURRENT_TRACE.step4_final_response.total_tokens_both_calls
      }, null, 2)}</pre>`;
  }
}

window.addEventListener('keydown', (e) => {
  if (document.activeElement.tagName === 'INPUT') return;
  if (e.key === '1') switchTab('schemas');
  if (e.key === '2') switchTab('playground');
  if (e.key === 'a') selectTool(0);
  if (e.key === 'b') selectTool(1);
  if (e.key === 'q') selectStage(1);
  if (e.key === 'w') selectStage(2);
  if (e.key === 'e') selectStage(3);
  if (e.key === 'r') selectStage(4);
  if (e.key === 'x') runLiveCall();
  if (e.key === 'l') loadLastTrace();
});

init();
</script>
</body>
</html>
"""


class InspectorHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return  # Keep terminal clean

    def _send_json(self, obj, status=200):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            raw = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif self.path == "/api/tools":
            self._send_json({"model": MODEL, "tools": TOOLS})
        elif self.path == "/api/last":
            if TRACE_PATH.exists():
                self._send_json(json.loads(TRACE_PATH.read_text()))
            else:
                self._send_json({"error": "No trace yet"}, status=404)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/api/run":
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            prompt = body.get("prompt", "").strip()
            trace = run_tool_handshake(prompt)
            self._send_json(trace)
        else:
            self.send_error(404)


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), InspectorHandler)
    print(f"Tool-Call Inspector GUI running at http://{HOST}:{PORT} (Ctrl+C to stop)")
    server.serve_forever()
