"""Local OpenAI-compatible Gateway & CrewAI Mission Control Dashboard (FastAPI :8027).

Runs the real CrewAI SDK 100% deterministically with zero paid API keys:
  export OPENAI_API_BASE=http://127.0.0.1:8027/v1
  export OPENAI_API_KEY=local-demo-key

Drop-in compatible with live OpenAI, Anthropic, or Ollama endpoints simply by
changing OPENAI_API_BASE, OPENAI_API_KEY, and CREW_MODEL.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from crew_pipeline import SECURITY_DB, TELEMETRY_DB, run_release_crew

app = FastAPI(title="CrewAI Mission Control & Local Gateway", version="1.0.0")

# ---------------------------------------------------------------------------
# In-memory state for the CrewAI Mission Control & Task Pipeline Dashboard
# ---------------------------------------------------------------------------
CREW_ROSTER: list[dict[str, Any]] = [
    {
        "id": "analyst",
        "role": "Release Intelligence Analyst",
        "goal": "Inspect canary telemetry and isolate latency or error-rate anomalies.",
        "tool": "service_telemetry_lookup",
        "schema": "ReleaseFindings",
        "status": "IDLE",
        "calls": 0,
    },
    {
        "id": "security",
        "role": "Security & Compliance Reviewer",
        "goal": "Audit CVEs and compliance gates using upstream telemetry context.",
        "tool": "security_policy_audit",
        "schema": "SecurityVerdict",
        "status": "IDLE",
        "calls": 0,
    },
    {
        "id": "writer",
        "role": "Executive Briefing Writer",
        "goal": "Synthesize telemetry & security verdicts into a GO / NO-GO brief.",
        "tool": "context=[task1, task2]",
        "schema": "GoNoGoBrief",
        "status": "IDLE",
        "calls": 0,
    },
]

AUDIT_LOG: list[dict[str, Any]] = []
RUN_HISTORY: list[dict[str, Any]] = []


def _record_audit(agent: str, action: str, schema: str, status: str, latency_ms: float, detail: str) -> None:
    AUDIT_LOG.append(
        {
            "ts": datetime.now(timezone.utc).strftime("%H:%M:%S.%f")[:-3],
            "agent": agent,
            "action": action,
            "schema": schema,
            "status": status,
            "latency_ms": round(latency_ms, 1),
            "detail": detail,
        }
    )
    if len(AUDIT_LOG) > 60:
        del AUDIT_LOG[:-60]


def _bump_roster(role_key: str, status: str = "COMPLETE") -> None:
    for r in CREW_ROSTER:
        if r["id"] == role_key:
            r["calls"] += 1
            r["status"] = status


def _extract_release_id(text: str) -> str:
    m = re.search(r"REL-\d{4}-\d{3}", text.upper())
    return m.group(0) if m else "REL-2026-042"


def _build_findings(release_id: str) -> dict[str, Any]:
    rec = TELEMETRY_DB.get(release_id, TELEMETRY_DB["REL-2026-042"])
    return {
        "release_id": rec["release_id"],
        "service_name": rec["service_name"],
        "error_rate_pct": rec["error_rate_pct"],
        "p99_latency_ms": rec["p99_latency_ms"],
        "telemetry_status": rec["telemetry_status"],
        "anomalies": rec["anomalies"],
    }


def _build_security(release_id: str) -> dict[str, Any]:
    rec = SECURITY_DB.get(release_id, SECURITY_DB["REL-2026-042"])
    return {
        "release_id": rec["release_id"],
        "critical_cves": rec["critical_cves"],
        "high_cves": rec["high_cves"],
        "policy_passed": rec["policy_passed"],
        "risk_level": rec["risk_level"],
        "required_mitigations": rec["required_mitigations"],
    }


def _build_brief(release_id: str) -> dict[str, Any]:
    tel = TELEMETRY_DB.get(release_id, TELEMETRY_DB["REL-2026-042"])
    sec = SECURITY_DB.get(release_id, SECURITY_DB["REL-2026-042"])
    go = tel["telemetry_status"] == "HEALTHY" and sec["policy_passed"]
    if go:
        return {
            "release_id": release_id,
            "decision": "GO",
            "confidence_score": 0.94,
            "executive_summary": (
                f"{tel['service_name']} canary is HEALTHY ({tel['error_rate_pct']}% errors, "
                f"{tel['p99_latency_ms']}ms p99) with 0 critical CVEs and all compliance gates passing."
            ),
            "action_items": [
                "Promote canary to 100% production traffic with 15-minute error-rate watch",
                sec["required_mitigations"][0],
            ],
        }
    return {
        "release_id": release_id,
        "decision": "NO-GO",
        "confidence_score": 0.98,
        "executive_summary": (
            f"HOLD {tel['service_name']} ({release_id}): telemetry is {tel['telemetry_status']} "
            f"({tel['error_rate_pct']}% errors, {tel['p99_latency_ms']}ms p99) and security found "
            f"{sec['critical_cves']} critical CVEs with policy_passed=False."
        ),
        "action_items": list(sec["required_mitigations"]),
    }


def _tool_names_from_req(body: dict[str, Any]) -> list[str]:
    names = []
    for t in body.get("tools") or []:
        fn = t.get("function") or {}
        if fn.get("name"):
            names.append(fn["name"])
    return names


def _has_tool_result(messages: list[dict[str, Any]], tool_name: str) -> bool:
    for msg in messages:
        if msg.get("role") == "tool":
            if not tool_name or msg.get("name") == tool_name or tool_name in json.dumps(msg):
                return True
        content = str(msg.get("content") or "")
        if "Observation:" in content and (
            "service_name" in content or "critical_cves" in content or "release_id" in content
        ):
            return True
    return False


def _make_response(model: str, content: str | None = None, tool_calls: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    msg: dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": msg,
                "finish_reason": "tool_calls" if tool_calls else "stop",
            }
        ],
        "usage": {"prompt_tokens": 180, "completion_tokens": 96, "total_tokens": 276},
    }


def _tool_call_obj(name: str, arguments: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "id": f"call_{uuid.uuid4().hex[:10]}",
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments)},
        }
    ]


@app.post("/v1/chat/completions")
async def chat_completions(request: Request) -> JSONResponse:
    t0 = time.perf_counter()
    body = await request.json()
    model = body.get("model", "gpt-4o-mini")
    messages = body.get("messages") or []
    tools = _tool_names_from_req(body)
    response_format = body.get("response_format") or {}

    full_text = "\n".join(str(m.get("content") or "") for m in messages)
    sys_text = "\n".join(str(m.get("content") or "") for m in messages if m.get("role") == "system")
    release_id = _extract_release_id(full_text)

    # 1. Structured output converter call (response_format json_schema)
    rf_schema_name = ""
    if isinstance(response_format, dict):
        js = response_format.get("json_schema") or {}
        rf_schema_name = str(js.get("name") or "")

    if rf_schema_name == "ReleaseFindings":
        payload = _build_findings(release_id)
        _record_audit("Release Intelligence Analyst", "pydantic_validate", "ReleaseFindings", "PASS", (time.perf_counter() - t0) * 1000, f"{payload['service_name']} {payload['telemetry_status']}")
        return JSONResponse(_make_response(model, content=json.dumps(payload)))
    if rf_schema_name == "SecurityVerdict":
        payload = _build_security(release_id)
        _record_audit("Security & Compliance Reviewer", "pydantic_validate", "SecurityVerdict", "PASS", (time.perf_counter() - t0) * 1000, f"risk={payload['risk_level']} policy={payload['policy_passed']}")
        return JSONResponse(_make_response(model, content=json.dumps(payload)))
    if rf_schema_name == "GoNoGoBrief":
        payload = _build_brief(release_id)
        _record_audit("Executive Briefing Writer", "pydantic_validate", "GoNoGoBrief", "PASS", (time.perf_counter() - t0) * 1000, f"decision={payload['decision']} conf={payload['confidence_score']}")
        return JSONResponse(_make_response(model, content=json.dumps(payload)))

    # 2. Hierarchical Crew Manager delegation
    is_manager = "Crew Manager" in sys_text or "Delegate work to coworker" in " ".join(tools) or "delegate_work" in " ".join(tools)
    if is_manager:
        delegate_tool = next((t for t in tools if "delegate" in t.lower()), None)
        if "ReleaseFindings" in full_text or "canary telemetry" in full_text.lower():
            target_coworker = "Release Intelligence Analyst"
            out_obj = _build_findings(release_id)
            schema_name = "ReleaseFindings"
        elif "SecurityVerdict" in full_text or "security posture" in full_text.lower():
            target_coworker = "Security & Compliance Reviewer"
            out_obj = _build_security(release_id)
            schema_name = "SecurityVerdict"
        else:
            target_coworker = "Executive Briefing Writer"
            out_obj = _build_brief(release_id)
            schema_name = "GoNoGoBrief"

        if delegate_tool and not _has_tool_result(messages, ""):
            _record_audit("Crew Manager", f"delegate -> {target_coworker}", schema_name, "DELEGATED", (time.perf_counter() - t0) * 1000, f"release={release_id}")
            args = {
                "task": f"Execute {schema_name} analysis for release {release_id}.",
                "context": f"Release ID is {release_id}. Follow your role tool and return strict JSON.",
                "coworker": target_coworker,
            }
            return JSONResponse(_make_response(model, content=None, tool_calls=_tool_call_obj(delegate_tool, args)))

        _record_audit("Crew Manager", "manager_approve", schema_name, "PASS", (time.perf_counter() - t0) * 1000, f"Validated {schema_name}")
        return JSONResponse(_make_response(model, content=json.dumps(out_obj)))

    # 3. Release Intelligence Analyst
    if "Release Intelligence Analyst" in sys_text or "service_telemetry_lookup" in tools:
        if "service_telemetry_lookup" in tools and not _has_tool_result(messages, "service_telemetry_lookup"):
            _record_audit("Release Intelligence Analyst", "tool:service_telemetry_lookup", "ReleaseFindings", "CALL", (time.perf_counter() - t0) * 1000, f"release_id={release_id}")
            return JSONResponse(_make_response(model, content=None, tool_calls=_tool_call_obj("service_telemetry_lookup", {"release_id": release_id})))
        payload = _build_findings(release_id)
        _bump_roster("analyst")
        _record_audit("Release Intelligence Analyst", "emit_pydantic", "ReleaseFindings", "PASS", (time.perf_counter() - t0) * 1000, f"{payload['service_name']} {payload['error_rate_pct']}% err / {payload['p99_latency_ms']}ms p99")
        return JSONResponse(_make_response(model, content=json.dumps(payload)))

    # 4. Security & Compliance Reviewer
    if "Security & Compliance Reviewer" in sys_text or "security_policy_audit" in tools:
        if "security_policy_audit" in tools and not _has_tool_result(messages, "security_policy_audit"):
            _record_audit("Security & Compliance Reviewer", "tool:security_policy_audit", "SecurityVerdict", "CALL", (time.perf_counter() - t0) * 1000, f"release_id={release_id}")
            return JSONResponse(_make_response(model, content=None, tool_calls=_tool_call_obj("security_policy_audit", {"release_id": release_id})))
        payload = _build_security(release_id)
        _bump_roster("security")
        _record_audit("Security & Compliance Reviewer", "emit_pydantic", "SecurityVerdict", "PASS", (time.perf_counter() - t0) * 1000, f"critical={payload['critical_cves']} policy_passed={payload['policy_passed']}")
        return JSONResponse(_make_response(model, content=json.dumps(payload)))

    # 5. Executive Briefing Writer
    payload = _build_brief(release_id)
    _bump_roster("writer")
    _record_audit("Executive Briefing Writer", "emit_pydantic", "GoNoGoBrief", "PASS", (time.perf_counter() - t0) * 1000, f"decision={payload['decision']} conf={payload['confidence_score']}")
    return JSONResponse(_make_response(model, content=json.dumps(payload)))


# ---------------------------------------------------------------------------
# Dashboard REST Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/state")
def get_state() -> JSONResponse:
    return JSONResponse(
        {
            "roster": CREW_ROSTER,
            "runs": RUN_HISTORY[-10:],
            "audit_log": AUDIT_LOG[-24:],
            "releases": list(TELEMETRY_DB.keys()),
        }
    )


@app.post("/api/run")
async def trigger_run(request: Request) -> JSONResponse:
    body = await request.json()
    release_id = body.get("release_id", "REL-2026-042")
    process_mode = body.get("process_mode", "sequential")
    summary = await asyncio.to_thread(
        run_release_crew,
        release_id=release_id,
        process_mode=process_mode,
        base_url="http://127.0.0.1:8027/v1",
        verbose=False,
    )
    summary["run_id"] = f"run-{len(RUN_HISTORY) + 1:02d}"
    summary["ts"] = datetime.now(timezone.utc).strftime("%H:%M:%S")
    RUN_HISTORY.append(summary)
    return JSONResponse(summary)


@app.post("/api/reset")
def reset_state() -> JSONResponse:
    AUDIT_LOG.clear()
    RUN_HISTORY.clear()
    for r in CREW_ROSTER:
        r["status"] = "IDLE"
        r["calls"] = 0
    return JSONResponse({"ok": True})


# ---------------------------------------------------------------------------
# CrewAI Mission Control & Task Pipeline Dashboard (Web UI)
# ---------------------------------------------------------------------------
DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>CrewAI Mission Control — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #0c0a1d;
    --panel: #151230;
    --panel-2: #1d1842;
    --border: #312a66;
    --violet: #a855f7;
    --magenta: #ec4899;
    --cyan: #38bdf8;
    --green: #22c55e;
    --red: #ef4444;
    --text: #f1f5f9;
    --muted: #94a3b8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    background: radial-gradient(circle at 18% 12%, #241654 0%, var(--bg) 52%, #090715 100%);
    color: var(--text);
    min-height: 100vh;
    padding: 20px 26px;
  }
  header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 16px 22px; background: rgba(21,18,48,0.92);
    border: 1px solid var(--border); border-radius: 16px; margin-bottom: 18px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.35);
  }
  .brand { display: flex; align-items: center; gap: 14px; }
  .brand-dot {
    width: 42px; height: 42px; border-radius: 12px;
    background: linear-gradient(135deg, var(--violet), var(--magenta));
    display: flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: 18px; color: #fff;
  }
  .brand h1 { font-size: 20px; font-weight: 800; letter-spacing: -0.02em; }
  .brand p { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  select, button {
    font-family: inherit; font-size: 13px; font-weight: 600;
    border-radius: 10px; padding: 9px 14px; cursor: pointer; border: 1px solid var(--border);
  }
  select { background: var(--panel-2); color: var(--text); }
  .btn-seq { background: linear-gradient(135deg, #7c3aed, #a855f7); color: #fff; border: none; }
  .btn-hier { background: linear-gradient(135deg, #db2777, #ec4899); color: #fff; border: none; }
  .btn-reset { background: transparent; color: var(--muted); }
  button:disabled { opacity: 0.55; cursor: wait; }

  .grid { display: grid; grid-template-columns: 1.05fr 1.55fr; gap: 18px; }
  .card {
    background: rgba(21,18,48,0.92); border: 1px solid var(--border);
    border-radius: 16px; padding: 18px; box-shadow: 0 8px 24px rgba(0,0,0,0.28);
  }
  .card h2 {
    font-size: 14px; text-transform: uppercase; letter-spacing: 0.08em;
    color: #c4b5fd; margin-bottom: 14px; display: flex; justify-content: space-between;
  }
  .roster-item {
    background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px;
    padding: 13px 15px; margin-bottom: 10px;
  }
  .roster-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 5px; }
  .role-name { font-weight: 700; font-size: 15px; color: #fff; }
  .pill {
    font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px;
    background: rgba(168,85,247,0.18); color: #d8b4fe; border: 1px solid rgba(168,85,247,0.4);
  }
  .pill.pass { background: rgba(34,197,94,0.16); color: #86efac; border-color: rgba(34,197,94,0.45); }
  .pill.fail { background: rgba(239,68,68,0.16); color: #fca5a5; border-color: rgba(239,68,68,0.45); }
  .pill.mag { background: rgba(236,72,153,0.16); color: #f9a8d4; border-color: rgba(236,72,153,0.45); }
  .roster-goal { font-size: 12px; color: var(--muted); line-height: 1.45; }
  .roster-meta { display: flex; gap: 10px; margin-top: 8px; font-size: 11px; color: var(--cyan); font-family: monospace; }

  .dag { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 16px; }
  .dag-node {
    background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px;
    padding: 12px; position: relative;
  }
  .dag-node.validated { border-color: var(--green); box-shadow: 0 0 18px rgba(34,197,94,0.15); }
  .dag-step { font-size: 11px; color: #f472b6; font-weight: 700; margin-bottom: 4px; }
  .dag-title { font-size: 14px; font-weight: 700; margin-bottom: 4px; }
  .dag-schema { font-family: monospace; font-size: 12px; color: var(--cyan); margin-bottom: 8px; }
  pre.json-box {
    background: #0a0818; border: 1px solid #262052; border-radius: 8px;
    padding: 9px; font-size: 11px; color: #e2e8f0; overflow-x: auto; max-height: 155px;
    font-family: 'Cascadia Code', monospace; line-height: 1.4;
  }

  .verdict-bar {
    display: flex; justify-content: space-between; align-items: center;
    background: linear-gradient(90deg, rgba(124,58,237,0.22), rgba(236,72,153,0.16));
    border: 1px solid rgba(168,85,247,0.45); border-radius: 12px;
    padding: 12px 16px; margin-bottom: 16px;
  }
  .verdict-big { font-size: 18px; font-weight: 800; }
  .verdict-big.go { color: var(--green); }
  .verdict-big.nogo { color: var(--red); }

  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th { text-align: left; color: var(--muted); font-weight: 600; padding: 7px 8px; border-bottom: 1px solid var(--border); }
  td { padding: 7px 8px; border-bottom: 1px solid rgba(49,42,102,0.45); font-family: monospace; }
  .audit-wrap { max-height: 230px; overflow-y: auto; }
</style>
</head>
<body>
<header>
  <div class="brand">
    <div class="brand-dot">CA</div>
    <div>
      <h1>CrewAI Mission Control &amp; Task Pipeline Dashboard</h1>
      <p>Emmanuel Corels Academy · Role-Based Multi-Agent Collaboration · Pydantic Structured Pipelines</p>
    </div>
  </div>
  <div class="controls">
    <select id="releaseSelect">
      <option value="REL-2026-042">REL-2026-042 (checkout-api · Healthy)</option>
      <option value="REL-2026-043">REL-2026-043 (payments-gateway · High-Risk)</option>
    </select>
    <button id="btnSeq" class="btn-seq" onclick="runCrew('sequential')">Run Process.sequential</button>
    <button id="btnHier" class="btn-hier" onclick="runCrew('hierarchical')">Run Process.hierarchical</button>
    <button id="btnReset" class="btn-reset" onclick="resetAll()">Reset</button>
  </div>
</header>

<div class="grid">
  <div style="display:flex;flex-direction:column;gap:18px;">
    <div class="card">
      <h2><span>Live Crew Roster (3 Specialists)</span><span id="rosterBadge" class="pill">READY</span></h2>
      <div id="rosterList"></div>
    </div>
    <div class="card">
      <h2><span>Topology Latency Comparison</span><span class="pill mag">Process Mode</span></h2>
      <div id="compareBox" style="font-size:13px;color:#cbd5e1;line-height:1.7;">
        Run Sequential and Hierarchical pipelines to compare handoff latency and Manager delegation overhead.
      </div>
    </div>
  </div>

  <div style="display:flex;flex-direction:column;gap:18px;">
    <div class="card">
      <h2><span>Structured Task Pipeline DAG &amp; Pydantic Artifacts</span><span id="modeBadge" class="pill">AWAITING RUN</span></h2>
      <div id="verdictBar" class="verdict-bar" style="display:none;">
        <div>
          <div style="font-size:11px;color:#c4b5fd;text-transform:uppercase;letter-spacing:0.06em;">Final GoNoGoBrief Verdict</div>
          <div id="verdictText" class="verdict-big">GO</div>
        </div>
        <div id="verdictMeta" style="text-align:right;font-size:12px;color:#e2e8f0;"></div>
      </div>
      <div id="dagGrid" class="dag"></div>
    </div>

    <div class="card">
      <h2><span>Execution Audit Log (Tools, Delegation &amp; Schema Validation)</span><span id="auditCount" class="pill">0 events</span></h2>
      <div class="audit-wrap">
        <table>
          <thead><tr><th>Time</th><th>Agent</th><th>Action</th><th>Schema</th><th>Status</th><th>Detail</th></tr></thead>
          <tbody id="auditBody"></tbody>
        </table>
      </div>
    </div>
  </div>
</div>

<script>
function render(state) {
  var rosterEl = document.getElementById('rosterList');
  rosterEl.innerHTML = state.roster.map(function(r) {
    var cls = r.status === 'COMPLETE' ? 'pass' : '';
    return '<div class="roster-item">' +
      '<div class="roster-top">' +
        '<span class="role-name">' + r.role + '</span>' +
        '<span class="pill ' + cls + '">' + r.status + ' · ' + r.calls + ' calls</span>' +
      '</div>' +
      '<div class="roster-goal">' + r.goal + '</div>' +
      '<div class="roster-meta"><span>Tool: ' + r.tool + '</span><span>Output: ' + r.schema + '</span></div>' +
    '</div>';
  }).join('');

  var runs = state.runs || [];
  var latest = runs.length ? runs[runs.length - 1] : null;
  var dagEl = document.getElementById('dagGrid');
  if (latest) {
    document.getElementById('modeBadge').textContent = 'Process.' + latest.process_mode + ' · ' + latest.elapsed_ms + ' ms';
    var vb = document.getElementById('verdictBar');
    vb.style.display = 'flex';
    var dec = (latest.final_brief && latest.final_brief.decision) || 'UNKNOWN';
    var vt = document.getElementById('verdictText');
    vt.textContent = dec + ' — ' + latest.release_id;
    vt.className = 'verdict-big ' + (dec === 'GO' ? 'go' : 'nogo');
    document.getElementById('verdictMeta').innerHTML =
      'Confidence: <b>' + (latest.final_brief ? latest.final_brief.confidence_score : 'N/A') + '</b><br/>' +
      'Mode: <b>Process.' + latest.process_mode + '</b> (' + latest.elapsed_ms + ' ms)';

    dagEl.innerHTML = latest.tasks.map(function(t) {
      var valCls = t.validated ? 'validated' : '';
      var ctxTxt = t.step > 1 ? ' · context=[upstream]' : ' · entry';
      var okTxt = t.validated ? ' ✓ VALIDATED' : '';
      return '<div class="dag-node ' + valCls + '">' +
        '<div class="dag-step">TASK ' + t.step + ctxTxt + '</div>' +
        '<div class="dag-title">' + t.agent + '</div>' +
        '<div class="dag-schema">' + t.schema + okTxt + '</div>' +
        '<pre class="json-box">' + JSON.stringify(t.pydantic || {}, null, 2) + '</pre>' +
      '</div>';
    }).join('');
  } else {
    document.getElementById('verdictBar').style.display = 'none';
    dagEl.innerHTML = ['ReleaseFindings', 'SecurityVerdict', 'GoNoGoBrief'].map(function(s, i) {
      return '<div class="dag-node">' +
        '<div class="dag-step">TASK ' + (i + 1) + '</div>' +
        '<div class="dag-title">' + state.roster[i].role + '</div>' +
        '<div class="dag-schema">output_pydantic=' + s + '</div>' +
        '<pre class="json-box">{ "status": "waiting_for_kickoff" }</pre>' +
      '</div>';
    }).join('');
  }

  var seqRun = runs.slice().reverse().find(function(r) { return r.process_mode === 'sequential'; });
  var hierRun = runs.slice().reverse().find(function(r) { return r.process_mode === 'hierarchical'; });
  if (seqRun || hierRun) {
    var html = '';
    if (seqRun) html += '<div><b>Process.sequential</b> (' + seqRun.release_id + '): <span style="color:#86efac">' + seqRun.elapsed_ms + ' ms</span> · ' + (seqRun.final_brief ? seqRun.final_brief.decision : '') + '</div>';
    if (hierRun) html += '<div><b>Process.hierarchical</b> (' + hierRun.release_id + '): <span style="color:#f9a8d4">' + hierRun.elapsed_ms + ' ms</span> · ' + (hierRun.final_brief ? hierRun.final_brief.decision : '') + '</div>';
    if (seqRun && hierRun) {
      var diff = (hierRun.elapsed_ms - seqRun.elapsed_ms).toFixed(1);
      html += '<div style="margin-top:6px;color:#c4b5fd;">Manager delegation delta: <b>' + (diff >= 0 ? '+' : '') + diff + ' ms</b></div>';
    }
    document.getElementById('compareBox').innerHTML = html;
  }

  var logs = state.audit_log || [];
  document.getElementById('auditCount').textContent = logs.length + ' events';
  document.getElementById('auditBody').innerHTML = logs.slice().reverse().map(function(ev) {
    var pcls = ev.status === 'PASS' ? 'pass' : (ev.status === 'DELEGATED' ? 'mag' : '');
    return '<tr>' +
      '<td>' + ev.ts + '</td>' +
      '<td>' + ev.agent + '</td>' +
      '<td>' + ev.action + '</td>' +
      '<td>' + ev.schema + '</td>' +
      '<td><span class="pill ' + pcls + '">' + ev.status + '</span></td>' +
      '<td>' + ev.detail + '</td>' +
    '</tr>';
  }).join('');
}

async function refresh() {
  var res = await fetch('/api/state');
  render(await res.json());
}

async function runCrew(mode) {
  var rel = document.getElementById('releaseSelect').value;
  document.getElementById('btnSeq').disabled = true;
  document.getElementById('btnHier').disabled = true;
  document.getElementById('rosterBadge').textContent = 'RUNNING ' + mode.toUpperCase() + '...';
  try {
    await fetch('/api/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ release_id: rel, process_mode: mode })
    });
    await refresh();
    document.getElementById('rosterBadge').textContent = 'COMPLETE';
  } finally {
    document.getElementById('btnSeq').disabled = false;
    document.getElementById('btnHier').disabled = false;
  }
}

async function resetAll() {
  await fetch('/api/reset', { method: 'POST' });
  await refresh();
  document.getElementById('rosterBadge').textContent = 'READY';
}

refresh();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(DASHBOARD_HTML)
