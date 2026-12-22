"""Local OpenAI-compatible benchmark gateway + Live Benchmark & Decision Matrix Studio UI."""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
import uuid
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from decision_matrix import AdvisorRequest, FRAMEWORK_META, SCENARIO_PRESETS, recommend_framework
from schemas import TriageDecision, check_refund_policy, lookup_incident_record

LAB_DIR = Path(__file__).resolve().parent
REPORT_PATH = LAB_DIR / "benchmark_report.json"
BENCH_LATENCY_MS = float(os.environ.get("BENCH_LATENCY_MS", "15"))

app = FastAPI(title="Agent Framework Benchmark Gateway & Studio", version="1.0.0")
_GATEWAY_STATS = {"completions_served": 0, "latency_ms": BENCH_LATENCY_MS}


def _extract_incident_id(messages: list[dict]) -> str:
    joined = " ".join(str(m.get("content", "")) for m in messages)
    m = re.search(r"INC-\d+", joined.upper())
    return m.group(0) if m else "INC-4028"


def _build_decision(incident_id: str) -> TriageDecision:
    rec = lookup_incident_record(incident_id)
    pol = check_refund_policy(rec["customer_tier"], float(rec["requested_refund_usd"]))
    return TriageDecision(
        incident_id=rec["incident_id"],
        customer_tier=rec["customer_tier"],
        root_cause=rec["root_cause"],
        refund_approved=pol["refund_approved"],
        refund_amount_usd=float(rec["requested_refund_usd"]) if pol["refund_approved"] else 0.0,
        priority=rec["priority"],
        policy_check_passed=pol["policy_check_passed"],
        recommended_action=pol["recommended_action"],
    )


def _tool_names_from_request(body: dict) -> list[str]:
    names = []
    for t in body.get("tools") or []:
        fn = t.get("function") or {}
        if fn.get("name"):
            names.append(fn["name"])
    return names


@app.get("/health")
async def health():
    return {"status": "ok", "gateway": "local-bench-gateway", "stats": _GATEWAY_STATS}


@app.post("/v1/chat/completions")
async def chat_completions(body: dict):
    """Deterministic OpenAI-compatible completions endpoint with controlled latency."""
    await asyncio.sleep(BENCH_LATENCY_MS / 1000.0)
    _GATEWAY_STATS["completions_served"] += 1

    messages = body.get("messages") or []
    incident_id = _extract_incident_id(messages)
    tool_names = _tool_names_from_request(body)
    tool_msgs = [m for m in messages if m.get("role") == "tool"]
    rec = lookup_incident_record(incident_id)

    lookup_tool = next((n for n in tool_names if "lookup" in n), None)
    policy_tool = next((n for n in tool_names if "policy" in n), None)

    now = int(time.time())
    completion_id = f"chatcmpl-bench-{uuid.uuid4().hex[:10]}"

    # Step 1: invoke incident lookup tool when tools are offered and no tool output yet
    if lookup_tool and len(tool_msgs) == 0:
        return {
            "id": completion_id,
            "object": "chat.completion",
            "created": now,
            "model": body.get("model", "bench-gpt-4o-mini"),
            "choices": [{
                "index": 0,
                "finish_reason": "tool_calls",
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": f"call_lookup_{uuid.uuid4().hex[:8]}",
                        "type": "function",
                        "function": {
                            "name": lookup_tool,
                            "arguments": json.dumps({"incident_id": incident_id}),
                        },
                    }],
                },
            }],
            "usage": {"prompt_tokens": 96, "completion_tokens": 22, "total_tokens": 118},
        }

    # Step 2: invoke refund policy check tool after incident lookup
    if policy_tool and len(tool_msgs) == 1:
        return {
            "id": completion_id,
            "object": "chat.completion",
            "created": now,
            "model": body.get("model", "bench-gpt-4o-mini"),
            "choices": [{
                "index": 0,
                "finish_reason": "tool_calls",
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": f"call_policy_{uuid.uuid4().hex[:8]}",
                        "type": "function",
                        "function": {
                            "name": policy_tool,
                            "arguments": json.dumps({
                                "customer_tier": rec["customer_tier"],
                                "amount_usd": float(rec["requested_refund_usd"]),
                            }),
                        },
                    }],
                },
            }],
            "usage": {"prompt_tokens": 148, "completion_tokens": 26, "total_tokens": 174},
        }

    # Step 3 (or CrewAI direct structured completion): emit exact TriageDecision JSON
    decision_json = _build_decision(incident_id).model_dump_json()
    return {
        "id": completion_id,
        "object": "chat.completion",
        "created": now,
        "model": body.get("model", "bench-gpt-4o-mini"),
        "choices": [{
            "index": 0,
            "finish_reason": "stop",
            "message": {
                "role": "assistant",
                "content": decision_json,
            },
        }],
        "usage": {"prompt_tokens": 210, "completion_tokens": 84, "total_tokens": 294},
    }


@app.get("/api/latest-report")
async def latest_report():
    if REPORT_PATH.exists():
        return json.loads(REPORT_PATH.read_text())
    return {"error": "No benchmark report found yet. Run run_benchmark.py or click Run Benchmark."}


class RunBenchRequest(BaseModel):
    runs: int = 3
    incident_id: str = "INC-4028"


@app.post("/api/run-benchmark")
async def api_run_benchmark(req: RunBenchRequest):
    from run_benchmark import run_full_benchmark
    report = await asyncio.to_thread(
        run_full_benchmark,
        runs=max(1, min(req.runs, 10)),
        incident_id=req.incident_id,
        base_url="http://127.0.0.1:8028/v1",
        save_path=REPORT_PATH,
    )
    return report


@app.post("/api/advise")
async def api_advise(req: AdvisorRequest):
    return recommend_framework(req)


@app.get("/api/presets")
async def api_presets():
    return {"presets": SCENARIO_PRESETS, "frameworks": FRAMEWORK_META}


STUDIO_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Agent Framework Live Benchmark & Decision Matrix Studio</title>
  <style>
    :root {
      --bg: #0b0f17;
      --panel: #131a26;
      --panel-2: #192233;
      --border: #27344a;
      --text: #f3f6fc;
      --muted: #93a4bf;
      --amber: #f5b301;
      --cyan: #38bdf8;
      --emerald: #10b981;
      --violet: #a855f7;
      --red: #f43f5e;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Inter", "Segoe UI", system-ui, sans-serif;
      background: radial-gradient(circle at 18% 0%, #1c2436 0%, var(--bg) 60%);
      color: var(--text);
      padding: 28px 34px 40px;
    }
    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 22px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 18px;
    }
    .title h1 {
      margin: 0;
      font-size: 32px;
      letter-spacing: -0.02em;
      color: #fff;
    }
    .title h1 span { color: var(--amber); }
    .title p {
      margin: 6px 0 0;
      color: var(--muted);
      font-size: 16px;
    }
    .controls {
      display: flex;
      gap: 12px;
      align-items: center;
    }
    select, button {
      font-size: 15px;
      font-weight: 600;
      border-radius: 10px;
      padding: 11px 16px;
      border: 1px solid var(--border);
      background: var(--panel-2);
      color: var(--text);
      cursor: pointer;
    }
    button.primary {
      background: linear-gradient(135deg, #f5b301, #f97316);
      color: #0b0f17;
      border: none;
      box-shadow: 0 8px 24px rgba(245, 179, 1, 0.25);
    }
    button.primary:hover { filter: brightness(1.06); }
    .grid {
      display: grid;
      grid-template-columns: 1.25fr 1fr;
      gap: 22px;
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 22px;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.35);
    }
    .card h2 {
      margin: 0 0 14px;
      font-size: 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .badge {
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 999px;
      background: rgba(245, 179, 1, 0.14);
      color: var(--amber);
      border: 1px solid rgba(245, 179, 1, 0.35);
    }
    .metric-tabs {
      display: flex;
      gap: 8px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }
    .tab {
      padding: 8px 13px;
      font-size: 13px;
      border-radius: 8px;
      background: var(--panel-2);
      border: 1px solid var(--border);
      color: var(--muted);
    }
    .tab.active {
      background: rgba(245, 179, 1, 0.18);
      color: var(--amber);
      border-color: var(--amber);
    }
    .bar-row {
      margin-bottom: 14px;
    }
    .bar-head {
      display: flex;
      justify-content: space-between;
      font-size: 15px;
      margin-bottom: 6px;
      font-weight: 600;
    }
    .bar-track {
      height: 22px;
      border-radius: 8px;
      background: #0d131f;
      border: 1px solid var(--border);
      overflow: hidden;
    }
    .bar-fill {
      height: 100%;
      border-radius: 8px;
      transition: width 0.45s ease;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      margin-top: 14px;
      font-size: 14px;
    }
    th, td {
      text-align: left;
      padding: 10px 8px;
      border-bottom: 1px solid var(--border);
    }
    th { color: var(--muted); font-weight: 600; }
    .preset-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-bottom: 14px;
    }
    .preset-btn {
      padding: 9px 11px;
      font-size: 13px;
      text-align: left;
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 9px;
      color: var(--text);
    }
    .preset-btn.active {
      border-color: var(--amber);
      background: rgba(245, 179, 1, 0.16);
      color: var(--amber);
    }
    .slider-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px 16px;
      margin-bottom: 16px;
    }
    .slider-item label {
      display: flex;
      justify-content: space-between;
      font-size: 13px;
      color: var(--muted);
      margin-bottom: 4px;
    }
    .slider-item input { width: 100%; accent-color: var(--amber); }
    .winner-box {
      background: linear-gradient(135deg, rgba(245, 179, 1, 0.14), rgba(56, 189, 248, 0.08));
      border: 1px solid rgba(245, 179, 1, 0.45);
      border-radius: 12px;
      padding: 14px 16px;
      margin-bottom: 14px;
    }
    .winner-title {
      font-size: 20px;
      font-weight: 800;
      color: var(--amber);
    }
    .winner-rationale {
      font-size: 14px;
      color: var(--text);
      margin-top: 6px;
      line-height: 1.45;
    }
    .rank-list {
      display: grid;
      gap: 8px;
    }
    .rank-item {
      display: flex;
      justify-content: space-between;
      padding: 8px 12px;
      background: var(--panel-2);
      border-radius: 8px;
      border: 1px solid var(--border);
      font-size: 14px;
    }
    .parity-section {
      margin-top: 22px;
    }
    .json-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 14px;
    }
    .json-card {
      background: #0d131f;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px;
    }
    .json-card h3 {
      margin: 0 0 8px;
      font-size: 14px;
      display: flex;
      justify-content: space-between;
    }
    .pass-pill {
      color: var(--emerald);
      font-size: 12px;
    }
    pre {
      margin: 0;
      font-family: "Cascadia Code", "DejaVu Sans Mono", monospace;
      font-size: 12px;
      color: #cbd5e1;
      white-space: pre-wrap;
      word-break: break-word;
      line-height: 1.4;
    }
  </style>
</head>
<body>
  <div class="topbar">
    <div class="title">
      <h1>Agent Framework <span>Live Benchmark</span> &amp; Decision Matrix Studio</h1>
      <p>Emmanuel Corels Academy · Identical Local Gateway (:8028) · Pure Python vs. LangGraph vs. OpenAI Agents SDK vs. CrewAI</p>
    </div>
    <div class="controls">
      <select id="incidentSelect">
        <option value="INC-4028">INC-4028 (Enterprise · $149 Auto-Approve)</option>
        <option value="INC-4031">INC-4031 (Pro · $45 Auto-Approve)</option>
        <option value="INC-4035">INC-4035 (Starter · $890 Guardrail Hold)</option>
      </select>
      <button id="runBtn" class="primary" onclick="runLiveBenchmark()">Run Live 4-Stack Benchmark</button>
    </div>
  </div>

  <div class="grid">
    <div class="card">
      <h2>
        <span>Head-to-Head Measured Performance</span>
        <span id="statusBadge" class="badge">Loaded Ground-Truth Report</span>
      </h2>
      <div class="metric-tabs">
        <button class="tab active" data-metric="cold_start_ms" onclick="selectMetric(this)">Cold-Start Import (ms)</button>
        <button class="tab" data-metric="overhead_ms" onclick="selectMetric(this)">Orchestration Overhead (ms)</button>
        <button class="tab" data-metric="peak_mem_mb" onclick="selectMetric(this)">Peak Memory (MB)</button>
        <button class="tab" data-metric="loc" onclick="selectMetric(this)">Implementation LOC</button>
      </div>
      <div id="barsContainer"></div>
      <table>
        <thead>
          <tr>
            <th>Framework</th>
            <th>Import ms</th>
            <th>Overhead ms</th>
            <th>Peak MB</th>
            <th>LOC</th>
            <th>Schema Pass</th>
          </tr>
        </thead>
        <tbody id="summaryBody"></tbody>
      </table>
    </div>

    <div class="card">
      <h2>
        <span>Architecture Decision Advisor</span>
        <span class="badge">Weighted Scoring Engine</span>
      </h2>
      <div class="preset-row">
        <button class="preset-btn active" id="preset-ultra_low_latency" onclick="applyPreset('ultra_low_latency')">Ultra-Low-Latency Microservice</button>
        <button class="preset-btn" id="preset-stateful_hitl_graph" onclick="applyPreset('stateful_hitl_graph')">Stateful HITL Approval Graph</button>
        <button class="preset-btn" id="preset-fast_mcp_handoffs" onclick="applyPreset('fast_mcp_handoffs')">Fast MCP &amp; Handoff Service</button>
        <button class="preset-btn" id="preset-role_based_ops_crew" onclick="applyPreset('role_based_ops_crew')">Role-Based Ops / Content Crew</button>
      </div>
      <div class="slider-grid" id="slidersGrid"></div>
      <div class="winner-box">
        <div class="winner-title" id="winnerTitle">Recommended: Pure Python</div>
        <div class="winner-rationale" id="winnerRationale">Loading weighted recommendation...</div>
      </div>
      <div class="rank-list" id="rankList"></div>
    </div>
  </div>

  <div class="card parity-section">
    <h2>
      <span>Side-by-Side Verified Pydantic Output Parity</span>
      <span id="parityBadge" class="badge">4/4 Identical TriageDecision Schemas</span>
    </h2>
    <div class="json-grid" id="jsonGrid"></div>
  </div>

  <script>
    const COLORS = {
      pure_python: "#f5b301",
      langgraph: "#38bdf8",
      openai_agents_sdk: "#10b981",
      crewai: "#a855f7",
    };
    const SLIDERS = [
      ["strict_latency", "Strict Latency"],
      ["stateful_hitl", "Stateful HITL Checkpoints"],
      ["native_mcp_handoffs", "Native MCP & Handoffs"],
      ["role_based_team", "Role-Based Multi-Agent Team"],
      ["minimal_dependencies", "Minimal Dependencies"],
      ["complex_branching", "Complex Cyclic Branching"],
    ];
    let currentReport = null;
    let activeMetric = "cold_start_ms";
    let presetsData = {};

    function initSliders() {
      const grid = document.getElementById("slidersGrid");
      grid.innerHTML = SLIDERS.map(([k, label]) => `
        <div class="slider-item">
          <label><span>${label}</span><strong id="val-${k}">3</strong></label>
          <input type="range" min="0" max="5" value="3" id="sl-${k}" oninput="onSliderChange()" />
        </div>
      `).join("");
    }

    function selectMetric(btn) {
      document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      activeMetric = btn.dataset.metric;
      renderReport();
    }

    function renderReport() {
      if (!currentReport || !currentReport.results) return;
      const rows = currentReport.results;
      const maxVal = Math.max(...rows.map(r => r[activeMetric]), 1);
      const unit = activeMetric === "loc" ? " lines" : activeMetric === "peak_mem_mb" ? " MB" : " ms";

      document.getElementById("barsContainer").innerHTML = rows.map(r => {
        const pct = Math.max(4, Math.round((r[activeMetric] / maxVal) * 100));
        return `
          <div class="bar-row">
            <div class="bar-head">
              <span>${r.name}</span>
              <span style="color:${COLORS[r.key]}">${r[activeMetric]}${unit}</span>
            </div>
            <div class="bar-track">
              <div class="bar-fill" style="width:${pct}%; background:${COLORS[r.key]}"></div>
            </div>
          </div>
        `;
      }).join("");

      document.getElementById("summaryBody").innerHTML = rows.map(r => `
        <tr>
          <td style="font-weight:700; color:${COLORS[r.key]}">${r.name}</td>
          <td>${r.cold_start_ms}</td>
          <td>${r.overhead_ms}</td>
          <td>${r.peak_mem_mb}</td>
          <td>${r.loc}</td>
          <td style="color:#10b981; font-weight:700">${r.schema_passes}/${r.runs}</td>
        </tr>
      `).join("");

      document.getElementById("parityBadge").textContent = currentReport.output_parity
        ? "4/4 Identical TriageDecision Schemas"
        : "Schema Mismatch Detected";

      document.getElementById("jsonGrid").innerHTML = rows.map(r => `
        <div class="json-card">
          <h3>
            <span style="color:${COLORS[r.key]}">${r.name}</span>
            <span class="pass-pill">VALIDATED</span>
          </h3>
          <pre>${JSON.stringify(r.sample_output, null, 2)}</pre>
        </div>
      `).join("");
    }

    async function loadLatestReport() {
      const resp = await fetch("/api/latest-report");
      const data = await resp.json();
      if (data.results) {
        currentReport = data;
        document.getElementById("statusBadge").textContent =
          `${data.incident_id} · ${data.runs} runs/stack · ${data.gateway_latency_ms}ms controlled LLM`;
        renderReport();
      }
    }

    async function runLiveBenchmark() {
      const btn = document.getElementById("runBtn");
      const inc = document.getElementById("incidentSelect").value;
      btn.disabled = true;
      btn.textContent = "Benchmarking 4 Stacks...";
      document.getElementById("statusBadge").textContent = "Running live subprocess benchmark...";
      try {
        const resp = await fetch("/api/run-benchmark", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({runs: 3, incident_id: inc}),
        });
        currentReport = await resp.json();
        document.getElementById("statusBadge").textContent =
          `Live Run Complete · ${currentReport.incident_id} · ${currentReport.runs} runs/stack`;
        renderReport();
      } finally {
        btn.disabled = false;
        btn.textContent = "Run Live 4-Stack Benchmark";
      }
    }

    async function onSliderChange() {
      const payload = {};
      for (const [k] of SLIDERS) {
        const val = parseInt(document.getElementById("sl-" + k).value, 10);
        document.getElementById("val-" + k).textContent = val;
        payload[k] = val;
      }
      const resp = await fetch("/api/advise", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      document.getElementById("winnerTitle").textContent =
        `Recommended: ${data.winner.name} (${data.winner.score}/100)`;
      document.getElementById("winnerRationale").textContent = data.rationale;
      document.getElementById("rankList").innerHTML = data.ranking.map((r, idx) => `
        <div class="rank-item">
          <span>#${idx + 1} <strong style="color:${COLORS[r.key]}">${r.name}</strong> — ${r.tagline}</span>
          <strong>${r.score}</strong>
        </div>
      `).join("");
    }

    async function applyPreset(key) {
      document.querySelectorAll(".preset-btn").forEach(b => b.classList.remove("active"));
      const activeBtn = document.getElementById("preset-" + key);
      if (activeBtn) activeBtn.classList.add("active");
      const preset = presetsData[key];
      if (!preset) return;
      for (const [k, v] of Object.entries(preset.weights)) {
        const el = document.getElementById("sl-" + k);
        if (el) el.value = v;
      }
      await onSliderChange();
    }

    async function boot() {
      initSliders();
      const pres = await (await fetch("/api/presets")).json();
      presetsData = pres.presets;
      await applyPreset("ultra_low_latency");
      await loadLatestReport();
    }
    boot();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def studio_index():
    return HTMLResponse(STUDIO_HTML)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8028, log_level="warning")
