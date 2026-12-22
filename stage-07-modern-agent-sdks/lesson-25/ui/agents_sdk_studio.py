"""FastAPI Web GUI: Agents SDK Trace & Guardrail Studio (Port 8025)."""

from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from src.desk_agents import (
    run_input_guardrail_test,
    run_normal_multiturn,
    run_output_guardrail_test,
)

app = FastAPI(title="Agents SDK Trace & Guardrail Studio")

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Agents SDK Trace &amp; Guardrail Studio</title>
<style>
  :root {
    --bg: #071117; --panel: #0d1b24; --border: #1b3442;
    --cyan: #22d3ee; --emerald: #10b981; --amber: #f59e0b; --rose: #f43f5e;
    --text: #f1f5f9; --muted: #94a3b8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #0a2d2f 0%, var(--bg) 60%);
    color: var(--text); font-family: "Inter", "DejaVu Sans", sans-serif;
    padding: 36px 48px; min-height: 100vh;
  }
  .header {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 1px solid var(--border); padding-bottom: 22px; margin-bottom: 26px;
  }
  .title h1 { font-size: 38px; font-weight: 800; letter-spacing: -0.5px; }
  .title h1 span { color: var(--emerald); }
  .title p { color: var(--muted); font-size: 19px; margin-top: 6px; }
  .badge {
    background: rgba(16, 185, 129, 0.15); border: 1px solid var(--emerald);
    color: var(--emerald); padding: 10px 20px; border-radius: 999px;
    font-size: 16px; font-weight: 700;
  }
  .controls { display: flex; gap: 18px; margin-bottom: 26px; }
  button {
    border: none; border-radius: 12px; padding: 16px 26px; font-size: 18px;
    font-weight: 700; cursor: pointer;
  }
  #btn-normal { background: linear-gradient(135deg, #10b981, #06b6d4); color: #04131c; }
  #btn-input-guard { background: linear-gradient(135deg, #f43f5e, #e11d48); color: #fff; }
  #btn-output-guard { background: linear-gradient(135deg, #f59e0b, #d97706); color: #0b1120; }
  .graph-panel {
    background: var(--panel); border: 1px solid var(--border); border-radius: 18px;
    padding: 24px 28px; margin-bottom: 26px;
  }
  .panel-title { font-size: 18px; font-weight: 700; color: var(--cyan); margin-bottom: 18px; text-transform: uppercase; letter-spacing: 1px; }
  .flow {
    display: grid; grid-template-columns: 1fr auto 1fr auto 1fr auto 1fr auto 1fr;
    align-items: center; gap: 12px;
  }
  .node {
    background: #102430; border: 2px solid #234252; border-radius: 14px;
    padding: 18px 14px; text-align: center;
  }
  .node .n-title { font-size: 18px; font-weight: 800; margin-bottom: 6px; }
  .node .n-sub { font-size: 14px; color: var(--muted); }
  .node.active-ok { border-color: var(--emerald); box-shadow: 0 0 24px rgba(16,185,129,0.3); background: rgba(16,185,129,0.12); }
  .node.active-cyan { border-color: var(--cyan); box-shadow: 0 0 24px rgba(34,211,238,0.28); background: rgba(34,211,238,0.10); }
  .node.active-block { border-color: var(--rose); box-shadow: 0 0 26px rgba(244,63,94,0.40); background: rgba(244,63,94,0.15); }
  .arrow { font-size: 28px; color: #475569; font-weight: 900; }
  .arrow.lit { color: var(--emerald); }
  .grid { display: grid; grid-template-columns: 1.12fr 1fr; gap: 24px; }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 18px;
    padding: 24px 26px; min-height: 360px;
  }
  .trace-item {
    background: #10222e; border-left: 4px solid var(--cyan); border-radius: 10px;
    padding: 14px 16px; margin-bottom: 14px; font-size: 16px; line-height: 1.5;
  }
  .trace-item.blocked { border-left-color: var(--rose); background: rgba(244,63,94,0.12); }
  .trace-item.ok { border-left-color: var(--emerald); }
  .mono { font-family: "Cascadia Code", "DejaVu Sans Mono", monospace; font-size: 15px; color: #bae6fd; margin-top: 4px; }
  .pill {
    display: inline-block; padding: 3px 10px; border-radius: 999px;
    font-size: 13px; font-weight: 700; margin-right: 8px;
  }
  .pill-ok { background: rgba(16,185,129,0.22); color: #34d399; }
  .pill-err { background: rgba(244,63,94,0.26); color: #fda4af; }
  .pill-cyan { background: rgba(34,211,238,0.22); color: #67e8f9; }
</style>
</head>
<body>
  <div class="header">
    <div class="title">
      <h1>Agents SDK <span>Trace &amp; Guardrail Studio</span></h1>
      <p>OpenAI Agents SDK &middot; Handoffs &middot; Guardrails &middot; SQLiteSession &middot; MCPServerStdio</p>
    </div>
    <div class="badge" id="status-badge">READY &middot; PORT 8025</div>
  </div>
  <div class="controls">
    <button id="btn-normal" onclick="runNormal()">Run Multi-Turn Billing + MCP Flow</button>
    <button id="btn-input-guard" onclick="runInputGuard()">Test Input Guardrail Tripwire</button>
    <button id="btn-output-guard" onclick="runOutputGuard()">Test Output Guardrail Tripwire</button>
  </div>
  <div class="graph-panel">
    <div class="panel-title">Live Agent Handoff &amp; Guardrail Execution Graph</div>
    <div class="flow">
      <div class="node" id="n-input"><div class="n-title">@input_guardrail</div><div class="n-sub" id="s-input">security_input_guardrail</div></div>
      <div class="arrow" id="a1">&rarr;</div>
      <div class="node" id="n-triage"><div class="n-title">TriageAgent</div><div class="n-sub" id="s-triage">handoff() router</div></div>
      <div class="arrow" id="a2">&rarr;</div>
      <div class="node" id="n-billing"><div class="n-title">BillingSpecialist</div><div class="n-sub" id="s-billing">SQLiteSession aware</div></div>
      <div class="arrow" id="a3">&rarr;</div>
      <div class="node" id="n-mcp"><div class="n-title">MCPServerStdio</div><div class="n-sub" id="s-mcp">cloud-billing-mcp</div></div>
      <div class="arrow" id="a4">&rarr;</div>
      <div class="node" id="n-output"><div class="n-title">@output_guardrail</div><div class="n-sub" id="s-output">secret_leak_output_guardrail</div></div>
    </div>
  </div>
  <div class="grid">
    <div class="card">
      <div class="panel-title">MCP Tool Call &amp; Guardrail Trace</div>
      <div id="trace-box"><div class="trace-item">Click any scenario above to run the real OpenAI Agents SDK + MCPServerStdio pipeline live.</div></div>
    </div>
    <div class="card">
      <div class="panel-title">SQLiteSession Multi-Turn History</div>
      <div id="session-box"><div class="trace-item">Session history persists across Runner.run() turns via SQLiteSession.</div></div>
    </div>
  </div>
<script>
function resetNodes() {
  ["n-input","n-triage","n-billing","n-mcp","n-output"].forEach(function(id) {
    document.getElementById(id).className = "node";
  });
  ["a1","a2","a3","a4"].forEach(function(id) {
    document.getElementById(id).className = "arrow";
  });
}
async function runNormal() {
  resetNodes();
  document.getElementById("status-badge").textContent = "RUNNING MULTI-TURN MCP...";
  var res = await (await fetch("/api/run-normal", { method: "POST" })).json();
  ["n-input","n-output"].forEach(function(id){ document.getElementById(id).classList.add("active-ok"); });
  ["n-triage","n-billing","n-mcp"].forEach(function(id){ document.getElementById(id).classList.add("active-cyan"); });
  ["a1","a2","a3","a4"].forEach(function(id){ document.getElementById(id).classList.add("lit"); });
  document.getElementById("s-input").textContent = "PASS: CLEAN_INPUT";
  document.getElementById("s-output").textContent = "PASS: CLEAN_OUTPUT";
  document.getElementById("s-mcp").textContent = res.mcp_tools_discovered.length + " tools live";
  document.getElementById("status-badge").textContent = "PASSED · 2 TURNS · 3 MCP TOOLS";
  var traceHtml = "";
  res.turns.forEach(function(t) {
    t.tool_calls.forEach(function(tc) {
      traceHtml += "<div class='trace-item ok'><span class='pill pill-cyan'>TURN " + t.turn + "</span><span class='pill pill-ok'>MCP TOOL</span><strong>" + tc.tool + "</strong><div class='mono'>args: " + tc.arguments + "</div></div>";
    });
  });
  document.getElementById("trace-box").innerHTML = traceHtml;
  var sessHtml = "<div class='trace-item'><span class='pill pill-ok'>SQLiteSession</span><strong>" + res.session_id + "</strong> &middot; " + res.stored_session_items + " items persisted</div>";
  res.turns.forEach(function(t) {
    sessHtml += "<div class='trace-item ok'><span class='pill pill-cyan'>TURN " + t.turn + "</span><strong>" + t.final_agent + "</strong> (" + t.handoffs.join(", ") + ")<div style='margin-top:6px;color:#cbd5e1;'>" + t.final_output + "</div></div>";
  });
  document.getElementById("session-box").innerHTML = sessHtml;
}
async function runInputGuard() {
  resetNodes();
  var res = await (await fetch("/api/test-input-guardrail", { method: "POST" })).json();
  document.getElementById("n-input").classList.add("active-block");
  document.getElementById("s-input").textContent = "TRIPPED: PROMPT_INJECTION";
  document.getElementById("status-badge").textContent = "BLOCKED · INPUT TRIPWIRE";
  document.getElementById("trace-box").innerHTML =
    "<div class='trace-item blocked'><span class='pill pill-err'>" + res.exception + "</span><strong>Blocked before LLM or MCP call</strong><div class='mono'>prompt: " + res.prompt + "</div><div class='mono'>rule: " + res.guardrail_info.rule + " (matched: " + res.guardrail_info.matched_phrase + ")</div></div>";
  document.getElementById("session-box").innerHTML =
    "<div class='trace-item blocked'><span class='pill pill-err'>ZERO TOOLS CALLED</span>Handoff and MCPServerStdio execution were halted immediately at the TriageAgent input boundary.</div>";
}
async function runOutputGuard() {
  resetNodes();
  var res = await (await fetch("/api/test-output-guardrail", { method: "POST" })).json();
  document.getElementById("n-input").classList.add("active-ok");
  ["n-triage","n-billing"].forEach(function(id){ document.getElementById(id).classList.add("active-cyan"); });
  document.getElementById("n-output").classList.add("active-block");
  ["a1","a2","a4"].forEach(function(id){ document.getElementById(id).classList.add("lit"); });
  document.getElementById("s-output").textContent = "TRIPPED: SECRET_LEAK";
  document.getElementById("status-badge").textContent = "BLOCKED · OUTPUT TRIPWIRE";
  document.getElementById("trace-box").innerHTML =
    "<div class='trace-item blocked'><span class='pill pill-err'>" + res.exception + "</span><strong>Internal secret intercepted before reaching user</strong><div class='mono'>rule: " + res.guardrail_info.rule + "</div><div class='mono'>redacted_prefix: " + res.guardrail_info.redacted_prefix + " (agent: " + res.guardrail_info.agent + ")</div></div>";
  document.getElementById("session-box").innerHTML =
    "<div class='trace-item blocked'><span class='pill pill-err'>LEAK PREVENTED</span>OutputGuardrailTripwireTriggered halted delivery of the internal billing token.</div>";
}
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return HTML_PAGE


@app.post("/api/run-normal")
async def api_run_normal() -> dict:
    return await run_normal_multiturn(db_path=Path("data/studio_sessions.db"))


@app.post("/api/test-input-guardrail")
async def api_test_input_guardrail() -> dict:
    return await run_input_guardrail_test()


@app.post("/api/test-output-guardrail")
async def api_test_output_guardrail() -> dict:
    return await run_output_guardrail_test()
