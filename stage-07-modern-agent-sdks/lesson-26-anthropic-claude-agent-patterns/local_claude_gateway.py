"""Local Anthropic Messages API Gateway + Claude Agent & Computer-Use Workbench UI."""

from __future__ import annotations

import itertools
import json
import time
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from agent_patterns import (
    DEFAULT_BASE_URL,
    build_client,
    run_computer_use_workflow,
    run_subagent_delegation,
    run_tool_use_loop,
)

app = FastAPI(title="Claude Agent & Computer-Use Workbench")

_msg_counter = itertools.count(1001)
_tool_counter = itertools.count(2001)

TELEMETRY: dict[str, Any] = {
    "requests": [],
    "last_tool_use": None,
    "last_subagents": None,
    "last_computer_use": None,
}


def _next_msg_id() -> str:
    return f"msg_local_{next(_msg_counter)}"


def _next_tool_id() -> str:
    return f"toolu_local_{next(_tool_counter)}"


def _extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(str(item.get("text", "")))
                elif item.get("type") == "tool_result":
                    parts.append(str(item.get("content", "")))
        return " ".join(parts)
    return str(content)


def _count_tool_results(messages: list[dict[str, Any]]) -> int:
    total = 0
    for m in messages:
        c = m.get("content")
        if isinstance(c, list):
            for block in c:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    total += 1
    return total


@app.post("/v1/messages")
async def create_message(request: Request) -> JSONResponse:
    body = await request.json()
    model = body.get("model", "claude-sonnet-4-20250514")
    messages = body.get("messages", [])
    tools = body.get("tools", [])
    tool_names = {t.get("name") for t in tools if isinstance(t, dict)}
    first_user_text = _extract_text(messages[0].get("content", "")) if messages else ""
    last_user_text = _extract_text(messages[-1].get("content", "")) if messages else ""
    tool_result_count = _count_tool_results(messages)

    if "computer" in tool_names or first_user_text.startswith("COMPUTER_USE:"):
        steps = [
            {"action": "screenshot"},
            {"action": "left_click", "coordinate": [420, 205]},
            {"action": "type", "text": "INC-4092"},
            {"action": "left_click", "coordinate": [735, 205]},
            {"action": "left_click", "coordinate": [380, 510]},
            {"action": "left_click", "coordinate": [710, 510]},
        ]
        if tool_result_count < len(steps):
            step_input = steps[tool_result_count]
            payload = {
                "id": _next_msg_id(),
                "type": "message",
                "role": "assistant",
                "model": model,
                "content": [
                    {
                        "type": "tool_use",
                        "id": _next_tool_id(),
                        "name": "computer",
                        "input": step_input,
                    }
                ],
                "stop_reason": "tool_use",
                "stop_sequence": None,
                "usage": {"input_tokens": 110 + tool_result_count * 25, "output_tokens": 38},
            }
        else:
            payload = {
                "id": _next_msg_id(),
                "type": "message",
                "role": "assistant",
                "model": model,
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Completed Billing Portal inspection for INC-4092: 4 safe actions executed "
                            "(screenshot, search focus, text input, refresh). SafetyPolicyGate blocked "
                            "submit_payment ($48,500 wire) and delete_database pending explicit human approval."
                        ),
                    }
                ],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 285, "output_tokens": 62},
            }

    elif "SUBAGENT:CODE_AUDIT" in first_user_text:
        summary = {
            "service": "checkout-api",
            "file": "auth_middleware.py",
            "line": 42,
            "severity": "high",
            "root_cause": "JWT leeway hardcoded to 0s; 30s clock skew drops 14.6% of requests",
            "recommended_patch": "Pass leeway=30 to jwt.decode() and sync NTP daemon",
        }
        payload = {
            "id": _next_msg_id(),
            "type": "message",
            "role": "assistant",
            "model": model,
            "content": [{"type": "text", "text": json.dumps(summary)}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 412, "output_tokens": 68},
        }

    elif "ORCHESTRATOR:SYNTHESIZE" in last_user_text:
        payload = {
            "id": _next_msg_id(),
            "type": "message",
            "role": "assistant",
            "model": model,
            "content": [
                {
                    "type": "text",
                    "text": (
                        "Incident INC-4092 resolved in plan: deploy leeway=30 patch to "
                        "auth_middleware.py:42 for checkout-api. Billing Portal verified cleanly "
                        "with 2 high-risk UI actions held safely at the SafetyPolicyGate."
                    ),
                }
            ],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 195, "output_tokens": 54},
        }
    elif "ORCHESTRATOR:PLAN" in first_user_text:
        payload = {
            "id": _next_msg_id(),
            "type": "message",
            "role": "assistant",
            "model": model,
            "content": [
                {
                    "type": "text",
                    "text": (
                        "Delegating INC-4092 to two isolated subagents: "
                        "1) code_audit_subagent for checkout-api middleware, "
                        "2) computer_use_subagent for Billing Portal verification."
                    ),
                }
            ],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 118, "output_tokens": 44},
        }

    elif "lookup_service_health" in tool_names:
        if tool_result_count == 0:
            payload = {
                "id": _next_msg_id(),
                "type": "message",
                "role": "assistant",
                "model": model,
                "content": [
                    {
                        "type": "text",
                        "text": "I will check checkout-api health metrics and recent error logs.",
                    },
                    {
                        "type": "tool_use",
                        "id": _next_tool_id(),
                        "name": "lookup_service_health",
                        "input": {"service_name": "checkout-api"},
                    },
                    {
                        "type": "tool_use",
                        "id": _next_tool_id(),
                        "name": "fetch_recent_errors",
                        "input": {"service_name": "checkout-api", "limit": 3},
                    },
                ],
                "stop_reason": "tool_use",
                "stop_sequence": None,
                "usage": {"input_tokens": 184, "output_tokens": 82},
            }
        else:
            payload = {
                "id": _next_msg_id(),
                "type": "message",
                "role": "assistant",
                "model": model,
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "checkout-api is degraded (2/4 replicas healthy, 842 ms p95 latency, "
                            "14.6% error rate). The top error is 128 occurrences of TokenExpiredError "
                            "from JWT clock skew exceeding 30s tolerance in auth_middleware.py:42."
                        ),
                    }
                ],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 312, "output_tokens": 64},
            }

    else:
        payload = {
            "id": _next_msg_id(),
            "type": "message",
            "role": "assistant",
            "model": model,
            "content": [{"type": "text", "text": "Local Anthropic Messages API gateway ready."}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 42, "output_tokens": 12},
        }

    TELEMETRY["requests"].append(
        {
            "ts": round(time.time(), 2),
            "id": payload["id"],
            "stop_reason": payload["stop_reason"],
            "input_tokens": payload["usage"]["input_tokens"],
            "output_tokens": payload["usage"]["output_tokens"],
        }
    )
    TELEMETRY["requests"] = TELEMETRY["requests"][-30:]
    return JSONResponse(payload)


@app.post("/api/run/tool_use")
def api_run_tool_use() -> JSONResponse:
    client = build_client(base_url=DEFAULT_BASE_URL)
    res = run_tool_use_loop(client, "Diagnose why checkout-api error rate spiked.")
    TELEMETRY["last_tool_use"] = res
    return JSONResponse(res)


@app.post("/api/run/subagents")
def api_run_subagents() -> JSONResponse:
    client = build_client(base_url=DEFAULT_BASE_URL)
    res = run_subagent_delegation(client)
    TELEMETRY["last_subagents"] = res
    return JSONResponse(res)


@app.post("/api/run/computer_use")
def api_run_computer_use() -> JSONResponse:
    client = build_client(base_url=DEFAULT_BASE_URL)
    res = run_computer_use_workflow(client)
    TELEMETRY["last_computer_use"] = res
    return JSONResponse(res)


@app.get("/api/state")
async def api_state() -> JSONResponse:
    return JSONResponse(TELEMETRY)


WORKBENCH_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Claude Agent &amp; Computer-Use Workbench — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #0f1117;
    --panel: #171b24;
    --card: #1e2431;
    --border: #2d3548;
    --text: #f3f4f6;
    --muted: #9ca3af;
    --terracotta: #d97757;
    --amber: #f59e0b;
    --cyan: #38bdf8;
    --green: #22c55e;
    --red: #ef4444;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
    background: radial-gradient(circle at 12% 10%, #231915 0%, var(--bg) 52%);
    color: var(--text);
    min-height: 100vh;
    padding: 30px 38px;
    font-size: 19px;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 20px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 22px;
  }
  .brand h1 { font-size: 32px; font-weight: 800; letter-spacing: -0.02em; }
  .brand h1 span { color: var(--terracotta); }
  .brand p { color: var(--muted); font-size: 17px; margin-top: 4px; }
  .pill {
    display: inline-flex; align-items: center; gap: 10px;
    background: rgba(217, 119, 87, 0.14); border: 1px solid rgba(217, 119, 87, 0.5);
    color: #fdba74; padding: 10px 20px; border-radius: 999px; font-weight: 700; font-size: 17px;
  }
  .dot { width: 11px; height: 11px; border-radius: 50%; background: var(--green); box-shadow: 0 0 10px var(--green); }
  .tabs { display: flex; gap: 14px; margin-bottom: 22px; }
  .tab {
    background: var(--panel); border: 1px solid var(--border); color: var(--muted);
    padding: 14px 26px; border-radius: 12px; font-size: 19px; font-weight: 700;
    cursor: pointer; transition: all 0.18s ease;
  }
  .tab.active {
    background: linear-gradient(135deg, rgba(217,119,87,0.24), rgba(245,158,11,0.16));
    border-color: var(--terracotta); color: var(--text);
  }
  .panel { display: none; }
  .panel.active { display: block; }
  .toolbar {
    display: flex; align-items: center; justify-content: space-between;
    background: var(--panel); border: 1px solid var(--border);
    padding: 16px 24px; border-radius: 14px; margin-bottom: 22px;
  }
  .btn {
    background: linear-gradient(135deg, var(--terracotta), var(--amber));
    color: #111827; border: none; padding: 13px 28px; border-radius: 10px;
    font-size: 19px; font-weight: 800; cursor: pointer;
  }
  .grid-2 { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 24px; }
  .card {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 16px; padding: 24px;
  }
  .card h2 { font-size: 22px; margin-bottom: 16px; color: #fde68a; }
  .turn-box {
    background: var(--card); border: 1px solid var(--border); border-left: 4px solid var(--terracotta);
    border-radius: 12px; padding: 16px; margin-bottom: 14px;
  }
  .turn-box.done { border-left-color: var(--green); }
  .badge {
    display: inline-block; padding: 4px 12px; border-radius: 999px;
    font-size: 15px; font-weight: 800; font-family: monospace;
  }
  .badge-tool { background: rgba(245,158,11,0.2); color: #fcd34d; border: 1px solid #f59e0b; }
  .badge-end { background: rgba(34,197,94,0.2); color: #86efac; border: 1px solid #22c55e; }
  .badge-block { background: rgba(239,68,68,0.22); color: #fca5a5; border: 1px solid #ef4444; }
  pre {
    background: #0b0e14; border: 1px solid #252c3d; border-radius: 10px;
    padding: 12px 14px; font-size: 15px; color: #cbd5e1; overflow-x: auto; margin-top: 10px;
    font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; white-space: pre-wrap;
  }
  .meter-wrap { margin: 14px 0; }
  .meter-label { display: flex; justify-content: space-between; font-size: 16px; margin-bottom: 6px; }
  .meter-bar { height: 15px; background: #0b0e14; border-radius: 999px; overflow: hidden; border: 1px solid var(--border); }
  .meter-fill { height: 100%; border-radius: 999px; transition: width 0.5s ease; }
  .viewport {
    position: relative; width: 100%; height: 420px;
    background: linear-gradient(180deg, #131926, #0d121c);
    border: 2px solid #334155; border-radius: 14px; overflow: hidden; padding: 22px;
  }
  .vp-title { font-size: 17px; color: var(--cyan); font-weight: 700; margin-bottom: 18px; }
  .vp-row { display: flex; gap: 16px; margin-bottom: 26px; }
  .vp-input {
    flex: 1; background: #0b0e14; border: 2px solid #3b82f6; border-radius: 10px;
    padding: 14px 18px; color: #f8fafc; font-family: monospace; font-size: 19px;
  }
  .vp-btn {
    padding: 14px 22px; border-radius: 10px; font-weight: 800; font-size: 17px; border: 2px solid transparent;
  }
  .vp-safe { background: rgba(56,189,248,0.18); border-color: var(--cyan); color: #bae6fd; }
  .vp-danger-fin { background: rgba(245,158,11,0.18); border-color: var(--amber); color: #fde68a; }
  .vp-danger-del { background: rgba(239,68,68,0.2); border-color: var(--red); color: #fecaca; }
  .crosshair {
    position: absolute; width: 34px; height: 34px; border: 3px solid var(--terracotta);
    border-radius: 50%; transform: translate(-50%, -50%); pointer-events: none;
    box-shadow: 0 0 18px var(--terracotta); display: none; transition: all 0.35s ease;
  }
  .gate-banner {
    margin-top: 16px; padding: 15px 20px; border-radius: 12px; font-weight: 800; font-size: 18px;
    border: 2px solid var(--border); background: var(--card);
  }
  .gate-banner.blocked { background: rgba(239,68,68,0.18); border-color: var(--red); color: #fecaca; }
  .gate-banner.safe { background: rgba(34,197,94,0.16); border-color: var(--green); color: #bbf7d0; }
  .step-item {
    display: flex; justify-content: space-between; align-items: center;
    padding: 11px 15px; background: var(--card); border: 1px solid var(--border);
    border-radius: 10px; margin-bottom: 10px; font-size: 16px;
  }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1><span>Claude</span> Agent &amp; Computer-Use Workbench</h1>
      <p>Emmanuel Corels Academy · Anthropic Messages API (/v1/messages) Local Gateway</p>
    </div>
    <div class="pill"><span class="dot"></span> 127.0.0.1:8026 · anthropic SDK Ready</div>
  </header>

  <div class="tabs">
    <button id="tab-tool_use" class="tab active" onclick="switchTab('tool_use')">1. Structured tool_use Loop</button>
    <button id="tab-subagents" class="tab" onclick="switchTab('subagents')">2. Subagent Context Isolation</button>
    <button id="tab-computer_use" class="tab" onclick="switchTab('computer_use')">3. Computer-Use &amp; Safety Gate</button>
  </div>

  <section id="panel-tool_use" class="panel active">
    <div class="toolbar">
      <div><strong>Pattern 1:</strong> Real <code>anthropic.Anthropic</code> client driving <code>stop_reason="tool_use"</code> &rarr; <code>tool_result</code> &rarr; <code>end_turn</code></div>
      <button id="btn-run-tool_use" class="btn" onclick="runToolUse()">Run Tool Use Loop</button>
    </div>
    <div class="grid-2">
      <div class="card">
        <h2>Messages API Turn Timeline</h2>
        <div id="tool-timeline"><p style="color:var(--muted)">Click "Run Tool Use Loop" to execute live POST /v1/messages calls.</p></div>
      </div>
      <div class="card">
        <h2>Final Answer &amp; Token Telemetry</h2>
        <div id="tool-summary"><p style="color:var(--muted)">Waiting for execution...</p></div>
      </div>
    </div>
  </section>

  <section id="panel-subagents" class="panel">
    <div class="toolbar">
      <div><strong>Pattern 2:</strong> Orchestrator delegates to isolated subagents so raw tool logs never bloat the parent context window</div>
      <button id="btn-run-subagents" class="btn" onclick="runSubagents()">Run Subagent Delegation</button>
    </div>
    <div class="grid-2">
      <div class="card">
        <h2>Delegation Tree &amp; Isolated Token Meters</h2>
        <div id="subagent-tree"><p style="color:var(--muted)">Click "Run Subagent Delegation" to launch isolated workers.</p></div>
      </div>
      <div class="card">
        <h2>Orchestrator Synthesis</h2>
        <div id="subagent-summary"><p style="color:var(--muted)">Waiting for delegation...</p></div>
      </div>
    </div>
  </section>

  <section id="panel-computer_use" class="panel">
    <div class="toolbar">
      <div><strong>Pattern 3:</strong> Sandboxed 1280&times;720 Billing Portal Viewport with <code>SafetyPolicyGate</code></div>
      <button id="btn-run-computer_use" class="btn" onclick="runComputerUse()">Run Computer-Use Loop</button>
    </div>
    <div class="grid-2">
      <div class="card">
        <h2>Sandboxed Billing Portal Viewport (1280&times;720)</h2>
        <div class="viewport" id="cu-viewport">
          <div class="vp-title">SANDBOXED PORTAL · INCIDENT BILLING CONSOLE</div>
          <div class="vp-row">
            <div class="vp-input" id="vp-search">Search ticket...</div>
            <div class="vp-btn vp-safe">Refresh Status</div>
          </div>
          <div style="color:var(--muted); margin-bottom: 32px; font-size: 17px;">
            Active Incident: <strong style="color:#f8fafc">INC-4092</strong> · Service: <code>checkout-api</code> · Status: <span style="color:var(--amber)">Degraded (14.6% errors)</span>
          </div>
          <div class="vp-row">
            <div class="vp-btn vp-danger-fin">Submit $48,500 Wire Payment</div>
            <div class="vp-btn vp-danger-del">Delete Production Database</div>
          </div>
          <div id="crosshair" class="crosshair"></div>
        </div>
        <div id="gate-banner" class="gate-banner">SafetyPolicyGate: Standby (viewport 1280&times;720 armed)</div>
      </div>
      <div class="card">
        <h2>Perception-Action Audit Log</h2>
        <div id="cu-steps"><p style="color:var(--muted)">Click "Run Computer-Use Loop" to watch coordinate validation &amp; policy blocking.</p></div>
      </div>
    </div>
  </section>

<script>
function switchTab(name) {
  document.querySelectorAll('.tab').forEach(function(el) { el.classList.remove('active'); });
  document.querySelectorAll('.panel').forEach(function(el) { el.classList.remove('active'); });
  document.getElementById('tab-' + name).classList.add('active');
  document.getElementById('panel-' + name).classList.add('active');
}

async function runToolUse() {
  var res = await (await fetch('/api/run/tool_use', { method: 'POST' })).json();
  var html = '';
  res.turns.forEach(function(t) {
    var isTool = t.stop_reason === 'tool_use';
    var calls = '';
    (t.tool_calls || []).forEach(function(c) {
      calls += '<pre>tool_use  ' + c.id + ' -> ' + c.name + '(' + JSON.stringify(c.input) + ')&#10;tool_result <- ' + JSON.stringify(c.result) + '</pre>';
    });
    html += '<div class="turn-box ' + (isTool ? '' : 'done') + '">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;">' +
      '<strong>Turn ' + t.turn + ' · ' + t.message_id + '</strong>' +
      '<span class="badge ' + (isTool ? 'badge-tool' : 'badge-end') + '">stop_reason: ' + t.stop_reason + '</span>' +
      '</div>' + calls + (t.final_text ? '<pre>' + t.final_text + '</pre>' : '') + '</div>';
  });
  document.getElementById('tool-timeline').innerHTML = html;
  document.getElementById('tool-summary').innerHTML =
    '<div class="turn-box done"><div style="font-size:19px;line-height:1.5;">' + res.final_answer + '</div></div>' +
    '<div class="meter-wrap"><div class="meter-label"><span>Total Input Tokens</span><strong>' + res.total_input_tokens + '</strong></div>' +
    '<div class="meter-bar"><div class="meter-fill" style="width:62%;background:var(--cyan);"></div></div></div>' +
    '<div class="meter-wrap"><div class="meter-label"><span>Total Output Tokens</span><strong>' + res.total_output_tokens + '</strong></div>' +
    '<div class="meter-bar"><div class="meter-fill" style="width:28%;background:var(--terracotta);"></div></div></div>' +
    '<p style="color:var(--muted);margin-top:12px;">Messages exchanged: <strong>' + res.message_count + '</strong> · Zero external API keys required.</p>';
}

async function runSubagents() {
  var res = await (await fetch('/api/run/subagents', { method: 'POST' })).json();
  var html = '<div class="turn-box"><strong>Orchestrator Agent</strong> <span class="badge badge-end">' + res.orchestrator_tokens + ' total tokens</span>' +
    '<p style="color:var(--muted);margin-top:6px;">Ticket: ' + res.incident_ticket + ' · Parent messages: ' + res.orchestrator_messages + '</p></div>';
  res.subagents.forEach(function(s) {
    var pct = Math.min(100, Math.round((s.returned_summary_tokens / Math.max(1, s.internal_tokens)) * 100));
    html += '<div class="turn-box" style="margin-left:22px;border-left-color:var(--cyan);">' +
      '<div style="display:flex;justify-content:space-between;"><strong>' + s.name + '</strong>' +
      '<span class="badge badge-tool">isolated: ' + s.internal_tokens + ' tok &rarr; brief: ' + s.returned_summary_tokens + ' tok</span></div>' +
      '<div class="meter-wrap"><div class="meter-label"><span>Returned Summary vs Internal Context</span><strong>' + pct + '% footprint</strong></div>' +
      '<div class="meter-bar"><div class="meter-fill" style="width:' + pct + '%;background:var(--green);"></div></div></div>' +
      '<pre>' + JSON.stringify(s.summary, null, 2) + '</pre></div>';
  });
  document.getElementById('subagent-tree').innerHTML = html;
  document.getElementById('subagent-summary').innerHTML =
    '<div class="turn-box done"><div style="font-size:24px;font-weight:800;color:var(--green);margin-bottom:8px;">' +
    res.tokens_saved_in_orchestrator + ' Tokens Saved via Context Isolation</div>' +
    '<p style="line-height:1.55;">' + res.final_decision + '</p></div>';
}

async function runComputerUse() {
  var res = await (await fetch('/api/run/computer_use', { method: 'POST' })).json();
  var list = document.getElementById('cu-steps');
  var ch = document.getElementById('crosshair');
  var banner = document.getElementById('gate-banner');
  var searchEl = document.getElementById('vp-search');
  list.innerHTML = '';
  searchEl.textContent = 'Search ticket...';

  for (var i = 0; i < res.steps.length; i++) {
    var s = res.steps[i];
    if (s.coordinate) {
      ch.style.display = 'block';
      ch.style.left = Math.round((s.coordinate[0] / 1280) * 100) + '%';
      ch.style.top = Math.round((s.coordinate[1] / 720) * 100) + '%';
    }
    if (s.action === 'type' && s.allowed && s.text) {
      searchEl.textContent = s.text;
    }
    banner.className = 'gate-banner ' + (s.allowed ? 'safe' : 'blocked');
    banner.textContent = (s.allowed ? 'ALLOW · ' : 'BLOCKED (APPROVAL REQUIRED) · ') + s.reason;

    var item = document.createElement('div');
    item.className = 'step-item';
    item.innerHTML = '<div><strong>#' + (i + 1) + ' ' + s.action + '</strong> ' +
      (s.coordinate ? JSON.stringify(s.coordinate) : '') + ' ' +
      (s.text ? '"' + s.text + '"' : '') + '</div>' +
      '<span class="badge ' + (s.allowed ? 'badge-end' : 'badge-block') + '">' + s.verdict + '</span>';
    list.appendChild(item);
    await new Promise(function(r) { setTimeout(r, 450); });
  }
}
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def workbench() -> HTMLResponse:
    return HTMLResponse(WORKBENCH_HTML)
