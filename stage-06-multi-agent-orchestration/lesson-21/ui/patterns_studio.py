"""Interactive Multi-Agent Patterns Studio Web UI (FastAPI on http://127.0.0.1:8021)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from src.router_pattern import route_request
from src.fanout_pattern import benchmark_fanout
from src.orchestrator_worker import run_orchestrator_worker
from src.evaluator_optimizer import run_evaluator_optimizer

app = FastAPI(title="Multi-Agent Patterns Studio — Emmanuel Corels Academy")


class RouterReq(BaseModel):
    query: str
    threshold: float = 0.60


class FanOutReq(BaseModel):
    artifact: str = "payments-api v2.4 PR #418"


class OrchestratorReq(BaseModel):
    goal: str = "Ship a Zero-Downtime API Migration Plan"


class EvaluatorReq(BaseModel):
    incident_id: str = "INC-2026-418"
    threshold: float = 0.90
    max_iterations: int = 3


@app.post("/api/router")
async def api_router(req: RouterReq) -> dict:
    return route_request(req.query, threshold=req.threshold).to_dict()


@app.post("/api/fanout")
async def api_fanout(req: FanOutReq) -> dict:
    return (await benchmark_fanout(req.artifact)).to_dict()


@app.post("/api/orchestrator")
async def api_orchestrator(req: OrchestratorReq) -> dict:
    return (await run_orchestrator_worker(req.goal)).to_dict()


@app.post("/api/evaluator")
async def api_evaluator(req: EvaluatorReq) -> dict:
    return run_evaluator_optimizer(
        req.incident_id, threshold=req.threshold, max_iterations=req.max_iterations
    ).to_dict()


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Multi-Agent Patterns Studio — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #070d1a;
    --panel: #0f172a;
    --card: #162238;
    --border: #263652;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --cyan: #38bdf8;
    --emerald: #34d399;
    --amber: #fbbf24;
    --rose: #fb7185;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #112240 0%, var(--bg) 55%);
    color: var(--text);
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    padding: 36px 48px;
    min-height: 100vh;
    font-size: 20px;
  }
  header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid var(--border);
    padding-bottom: 22px;
    margin-bottom: 28px;
  }
  .brand h1 { font-size: 36px; font-weight: 800; letter-spacing: -0.5px; }
  .brand h1 span { color: var(--cyan); }
  .brand p { color: var(--muted); font-size: 18px; margin-top: 6px; }
  .badge {
    background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.45);
    color: var(--cyan);
    padding: 10px 20px;
    border-radius: 999px;
    font-weight: 700;
    font-size: 17px;
  }
  .tabs {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
    margin-bottom: 28px;
  }
  .tab-btn {
    background: var(--panel);
    border: 2px solid var(--border);
    color: var(--muted);
    padding: 18px 20px;
    border-radius: 14px;
    font-size: 20px;
    font-weight: 700;
    cursor: pointer;
    transition: all 0.18s ease;
    text-align: left;
  }
  .tab-btn small { display: block; font-size: 14px; font-weight: 500; margin-top: 4px; opacity: 0.85; }
  .tab-btn.active {
    background: rgba(56, 189, 248, 0.15);
    border-color: var(--cyan);
    color: var(--text);
    box-shadow: 0 0 24px rgba(56, 189, 248, 0.18);
  }
  .panel {
    display: none;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 30px;
  }
  .panel.active { display: block; }
  .controls {
    display: flex;
    gap: 16px;
    margin-bottom: 24px;
    flex-wrap: wrap;
    align-items: center;
  }
  input[type="text"] {
    flex: 1;
    min-width: 360px;
    background: var(--bg);
    border: 1.5px solid var(--border);
    color: var(--text);
    padding: 16px 20px;
    border-radius: 12px;
    font-size: 20px;
  }
  button.run-btn {
    background: linear-gradient(135deg, #0284c7, #38bdf8);
    color: #031120;
    border: none;
    padding: 16px 32px;
    border-radius: 12px;
    font-size: 20px;
    font-weight: 800;
    cursor: pointer;
  }
  button.preset-btn {
    background: var(--card);
    border: 1px solid var(--border);
    color: var(--text);
    padding: 10px 16px;
    border-radius: 10px;
    font-size: 16px;
    cursor: pointer;
  }
  .presets { display: flex; gap: 10px; margin-bottom: 20px; flex-wrap: wrap; }
  .grid-2 { display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }
  .card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 22px;
  }
  .card h3 { font-size: 20px; margin-bottom: 10px; color: var(--cyan); }
  .metric-big { font-size: 40px; font-weight: 900; margin: 6px 0; }
  .pill {
    display: inline-block;
    padding: 5px 14px;
    border-radius: 999px;
    font-size: 15px;
    font-weight: 800;
    margin-right: 8px;
  }
  .pill-pass { background: rgba(52, 211, 153, 0.18); color: var(--emerald); border: 1px solid var(--emerald); }
  .pill-warn { background: rgba(251, 191, 36, 0.18); color: var(--amber); border: 1px solid var(--amber); }
  .pill-fail { background: rgba(251, 113, 133, 0.18); color: var(--rose); border: 1px solid var(--rose); }
  .pill-info { background: rgba(56, 189, 248, 0.18); color: var(--cyan); border: 1px solid var(--cyan); }
  .bar-wrap { margin: 14px 0; }
  .bar-label { display: flex; justify-content: space-between; font-size: 18px; margin-bottom: 6px; }
  .bar-track { background: #0a1222; border-radius: 999px; height: 24px; overflow: hidden; border: 1px solid var(--border); }
  .bar-fill { height: 100%; border-radius: 999px; transition: width 0.35s ease; }
  .fill-amber { background: linear-gradient(90deg, #f59e0b, #fbbf24); }
  .fill-emerald { background: linear-gradient(90deg, #059669, #34d399); }
  .fill-rose { background: linear-gradient(90deg, #e11d48, #fb7185); }
  .mono { font-family: 'Cascadia Code', 'DejaVu Sans Mono', monospace; font-size: 17px; color: #cbd5e1; line-height: 1.5; }
  ul.findings { margin-top: 10px; padding-left: 20px; color: #cbd5e1; font-size: 17px; line-height: 1.55; }
  .iter-card { margin-bottom: 16px; }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>Multi-Agent <span>Patterns Studio</span></h1>
      <p>Emmanuel Corels Academy &middot; Core Multi-Agent Topologies (100% Local &amp; Deterministic)</p>
    </div>
    <div class="badge">http://127.0.0.1:8021</div>
  </header>

  <div class="tabs">
    <button id="tab-router" class="tab-btn active" onclick="switchTab('router')">
      1. Intent Router
      <small>Confidence score + fallback escalation</small>
    </button>
    <button id="tab-fanout" class="tab-btn" onclick="switchTab('fanout')">
      2. Parallel Fan-Out
      <small>Sequential vs. asyncio.gather speedup</small>
    </button>
    <button id="tab-orchestrator" class="tab-btn" onclick="switchTab('orchestrator')">
      3. Orchestrator-Worker
      <small>Dynamic decomposition &amp; synthesis</small>
    </button>
    <button id="tab-evaluator" class="tab-btn" onclick="switchTab('evaluator')">
      4. Evaluator-Optimizer
      <small>Rubric scoring loop (&ge; 0.90 threshold)</small>
    </button>
  </div>

  <section id="panel-router" class="panel active">
    <div class="presets">
      <button id="preset-sec" class="preset-btn" onclick="setRouterQuery('Urgent: leaked API token triggered unauthorized firewall alert')">Security Incident</button>
      <button id="preset-bill" class="preset-btn" onclick="setRouterQuery('Customer was overbilled on invoice #8821 and needs a prorated refund')">Billing Refund</button>
      <button id="preset-ops" class="preset-btn" onclick="setRouterQuery('Production Kubernetes pod is in CrashLoopBackOff after deploy')">DevOps Rollback</button>
      <button id="preset-esc" class="preset-btn" onclick="setRouterQuery('Can you help me brainstorm team offsite themes for next quarter?')">Low-Confidence Escalation</button>
    </div>
    <div class="controls">
      <input id="router-input" type="text" value="Urgent: leaked API token triggered unauthorized firewall alert" />
      <button id="btn-run-router" class="run-btn" onclick="runRouter()">Route Request</button>
    </div>
    <div id="router-output"></div>
  </section>

  <section id="panel-fanout" class="panel">
    <div class="controls">
      <input id="fanout-input" type="text" value="payments-api v2.4 PR #418" />
      <button id="btn-run-fanout" class="run-btn" onclick="runFanOut()">Benchmark Sequential vs. Parallel</button>
    </div>
    <div id="fanout-output"></div>
  </section>

  <section id="panel-orchestrator" class="panel">
    <div class="controls">
      <input id="orch-input" type="text" value="Ship a Zero-Downtime API Migration Plan" />
      <button id="btn-run-orch" class="run-btn" onclick="runOrchestrator()">Decompose &amp; Dispatch Workers</button>
    </div>
    <div id="orch-output"></div>
  </section>

  <section id="panel-evaluator" class="panel">
    <div class="controls">
      <input id="eval-input" type="text" value="INC-2026-418" />
      <button id="btn-run-eval" class="run-btn" onclick="runEvaluator()">Run Evaluator-Optimizer Loop</button>
    </div>
    <div id="eval-output"></div>
  </section>

<script>
function switchTab(name) {
  document.querySelectorAll('.tab-btn').forEach(function(b) { b.classList.remove('active'); });
  document.querySelectorAll('.panel').forEach(function(p) { p.classList.remove('active'); });
  document.getElementById('tab-' + name).classList.add('active');
  document.getElementById('panel-' + name).classList.add('active');
}

function setRouterQuery(q) {
  document.getElementById('router-input').value = q;
  runRouter();
}

async function runRouter() {
  var query = document.getElementById('router-input').value;
  var res = await fetch('/api/router', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ query: query })
  });
  var d = await res.json();
  var pillClass = d.escalated ? 'pill-warn' : 'pill-pass';
  var statusTxt = d.escalated ? 'ESCALATED (FALLBACK)' : 'ROUTED TO SPECIALIST';
  var col = d.escalated ? '#fbbf24' : '#34d399';
  var barCls = d.escalated ? 'fill-amber' : 'fill-emerald';
  var pct = Math.round(d.confidence * 100);
  document.getElementById('router-output').innerHTML =
    '<div class="grid-2">' +
      '<div class="card">' +
        '<h3>Routing Decision</h3>' +
        '<span class="pill ' + pillClass + '">' + statusTxt + '</span>' +
        '<span class="pill pill-info">route: ' + d.route + '</span>' +
        '<div class="metric-big" style="color:' + col + '">' + pct + '% Confidence</div>' +
        '<p class="mono">Specialist: ' + d.specialist_agent + '<br/>Signals: [' + d.matched_signals.join(', ') + ']<br/>Estimated Context: ' + d.estimated_tokens + ' tokens</p>' +
      '</div>' +
      '<div class="card">' +
        '<h3>Specialist Agent Output</h3>' +
        '<p style="font-size:21px; line-height:1.55; margin-top:8px;">' + d.response + '</p>' +
        '<div class="bar-wrap" style="margin-top:20px;">' +
          '<div class="bar-label"><span>Confidence vs. 0.60 Threshold</span><span>' + d.confidence.toFixed(2) + '</span></div>' +
          '<div class="bar-track"><div class="bar-fill ' + barCls + '" style="width:' + pct + '%"></div></div>' +
        '</div>' +
      '</div>' +
    '</div>';
}

async function runFanOut() {
  var artifact = document.getElementById('fanout-input').value;
  var res = await fetch('/api/fanout', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ artifact: artifact })
  });
  var d = await res.json();
  var parPct = Math.max(12, Math.round((d.parallel_ms / d.sequential_ms) * 100));
  var cards = d.findings.map(function(f) {
    var stCls = f.status === 'PASS' ? 'pill-pass' : 'pill-warn';
    var items = f.findings.map(function(x) { return '<li>' + x + '</li>'; }).join('');
    return '<div class="card">' +
      '<h3>' + f.agent + '</h3>' +
      '<span class="pill ' + stCls + '">' + f.status + '</span>' +
      '<span class="pill pill-info">' + f.latency_ms + ' ms</span>' +
      '<p style="margin-top:10px; font-size:18px;">' + f.summary + '</p>' +
      '<ul class="findings">' + items + '</ul>' +
    '</div>';
  }).join('');
  document.getElementById('fanout-output').innerHTML =
    '<div class="card" style="margin-bottom:20px;">' +
      '<div style="display:flex; justify-content:space-between; align-items:center;">' +
        '<h3>Wall-Clock Latency Benchmark &mdash; ' + d.artifact + '</h3>' +
        '<span class="pill pill-pass" style="font-size:20px;">' + d.speedup.toFixed(2) + 'x Parallel Speedup</span>' +
      '</div>' +
      '<div class="bar-wrap">' +
        '<div class="bar-label"><span>Sequential Execution (1 agent at a time)</span><span>' + d.sequential_ms + ' ms</span></div>' +
        '<div class="bar-track"><div class="bar-fill fill-amber" style="width:100%"></div></div>' +
      '</div>' +
      '<div class="bar-wrap">' +
        '<div class="bar-label"><span>Async Parallel Fan-Out (asyncio.gather)</span><span>' + d.parallel_ms + ' ms</span></div>' +
        '<div class="bar-track"><div class="bar-fill fill-emerald" style="width:' + parPct + '%"></div></div>' +
      '</div>' +
    '</div>' +
    '<div class="grid-3">' + cards + '</div>';
}

async function runOrchestrator() {
  var goal = document.getElementById('orch-input').value;
  var res = await fetch('/api/orchestrator', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ goal: goal })
  });
  var d = await res.json();
  var cards = d.worker_results.map(function(w) {
    return '<div class="card">' +
      '<h3>' + w.subtask_id + ' &middot; ' + w.worker_type + '</h3>' +
      '<span class="pill pill-info">' + w.latency_ms + ' ms</span>' +
      '<p style="font-weight:700; margin-top:10px; font-size:19px;">' + w.title + '</p>' +
      '<p style="margin-top:8px; color:#cbd5e1; font-size:17px; line-height:1.5;">' + w.deliverable + '</p>' +
    '</div>';
  }).join('');
  document.getElementById('orch-output').innerHTML =
    '<div class="card" style="margin-bottom:20px; display:flex; justify-content:space-between; align-items:center;">' +
      '<div><h3>Dynamic Orchestrator Synthesis</h3><p class="mono">Goal: ' + d.goal + '</p></div>' +
      '<div><span class="pill pill-pass">' + d.subtask_count + ' Workers Spawned</span><span class="pill pill-info">Total: ' + d.total_ms + ' ms</span></div>' +
    '</div>' +
    '<div class="grid-2">' + cards + '</div>';
}

async function runEvaluator() {
  var incident_id = document.getElementById('eval-input').value;
  var res = await fetch('/api/evaluator', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ incident_id: incident_id, threshold: 0.90, max_iterations: 3 })
  });
  var d = await res.json();
  var iters = d.iterations.map(function(it) {
    var r = it.rubric;
    var pClass = it.passed ? 'pill-pass' : 'pill-fail';
    var bClass = it.passed ? 'fill-emerald' : (r.overall >= 0.75 ? 'fill-amber' : 'fill-rose');
    var pct = Math.round(r.overall * 100);
    var critHtml = it.critique.length
      ? '<p style="font-size:16px; color:#fbbf24; margin-top:8px;"><strong>Evaluator Critique:</strong> ' + it.critique.join(' | ') + '</p>'
      : '';
    return '<div class="card iter-card">' +
      '<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">' +
        '<h3>Attempt ' + it.attempt + ' of ' + d.max_iterations + '</h3>' +
        '<div>' +
          '<span class="pill ' + pClass + '">' + (it.passed ? 'PASS (>= 0.90)' : 'FAIL &mdash; OPTIMIZE') + '</span>' +
          '<span class="pill pill-info">Overall: ' + r.overall.toFixed(2) + '</span>' +
        '</div>' +
      '</div>' +
      '<div class="bar-wrap">' +
        '<div class="bar-label">' +
          '<span>Completeness ' + r.completeness.toFixed(2) + ' &middot; Metrics ' + r.metrics_accuracy.toFixed(2) + ' &middot; Actions ' + r.action_items.toFixed(2) + ' &middot; Tone ' + r.tone.toFixed(2) + '</span>' +
          '<span>' + pct + '%</span>' +
        '</div>' +
        '<div class="bar-track"><div class="bar-fill ' + bClass + '" style="width:' + pct + '%"></div></div>' +
      '</div>' +
      '<p style="font-size:17px; color:#cbd5e1; margin-top:8px; line-height:1.45;">' + it.draft + '</p>' +
      critHtml +
    '</div>';
  }).join('');
  document.getElementById('eval-output').innerHTML = iters;
}

window.addEventListener('DOMContentLoaded', function() { runRouter(); });
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return HTML_PAGE
