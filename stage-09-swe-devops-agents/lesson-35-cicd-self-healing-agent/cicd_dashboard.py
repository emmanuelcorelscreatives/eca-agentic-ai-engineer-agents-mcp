#!/usr/bin/env python3
"""PipeHealer Live CI/CD Build & Self-Healing Control Room (FastAPI, port 8035)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

from mcp_cicd_server import (
    SNAPSHOTS_DIR,
    TRACE_FILE,
    inspect_failed_job,
    reset_pipeline_repo,
    rollback_snapshot,
    run_local_ci_stages,
)
from pipe_healer_agent import STATE_FILE, run_pipe_healer

app = FastAPI(title="PipeHealer CI/CD Self-Healing Control Room")


def _load_trace() -> list[dict[str, Any]]:
    if not TRACE_FILE.exists():
        return []
    out = []
    for line in TRACE_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def _list_snapshots() -> list[dict[str, Any]]:
    if not SNAPSHOTS_DIR.exists():
        return []
    snaps = []
    for p in sorted(SNAPSHOTS_DIR.iterdir(), reverse=True):
        meta = p / "snapshot.json"
        if meta.exists():
            snaps.append(json.loads(meta.read_text(encoding="utf-8")))
    return snaps[:6]


def _current_state() -> dict[str, Any]:
    live_run = run_local_ci_stages()
    diagnosis = inspect_failed_job("408")
    saved = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}
    return {
        "live_run": live_run,
        "diagnosis": diagnosis,
        "postmortem": saved.get("postmortem") if live_run["overall_status"] == "GREEN" else None,
        "snapshots": _list_snapshots(),
        "trace": _load_trace(),
    }


@app.get("/api/state")
def api_state() -> JSONResponse:
    return JSONResponse(_current_state())


@app.post("/api/reset")
def api_reset() -> JSONResponse:
    reset_pipeline_repo()
    TRACE_FILE.write_text("", encoding="utf-8")
    inspect_failed_job("408")
    return JSONResponse(_current_state())


@app.post("/api/self-heal")
async def api_self_heal() -> JSONResponse:
    await run_pipe_healer(reset_first=True)
    return JSONResponse(_current_state())


@app.post("/api/rollback")
def api_rollback() -> JSONResponse:
    snaps = _list_snapshots()
    if snaps:
        rollback_snapshot(snaps[0]["snapshot_id"])
    return JSONResponse(_current_state())


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>PipeHealer — CI/CD Diagnostics &amp; Self-Healing Control Room</title>
<style>
  :root {
    --bg: #070d1a;
    --panel: #0e182c;
    --panel-2: #12203a;
    --border: #1e355e;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --cobalt: #3b82f6;
    --orange: #f97316;
    --teal: #14b8a6;
    --red: #ef4444;
    --green: #22c55e;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 18% 12%, #102447 0%, var(--bg) 52%);
    color: var(--text);
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    padding: 28px 34px;
    min-height: 100vh;
  }
  .topbar {
    display: flex; align-items: center; justify-content: space-between;
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 16px; padding: 20px 28px; margin-bottom: 22px;
    box-shadow: 0 12px 36px rgba(0,0,0,0.35);
  }
  .brand h1 { font-size: 28px; font-weight: 800; letter-spacing: -0.4px; }
  .brand h1 span { color: var(--orange); }
  .brand p { color: var(--muted); font-size: 15px; margin-top: 4px; }
  .controls { display: flex; align-items: center; gap: 14px; }
  .build-pill {
    padding: 10px 20px; border-radius: 999px; font-weight: 800; font-size: 16px;
    letter-spacing: 0.4px; border: 2px solid transparent;
  }
  .pill-failed { background: rgba(239,68,68,0.18); color: #fca5a5; border-color: var(--red); }
  .pill-green { background: rgba(34,197,94,0.18); color: #86efac; border-color: var(--green); }
  button {
    cursor: pointer; font-weight: 700; font-size: 15px; border-radius: 10px;
    padding: 12px 20px; border: 1px solid var(--border); transition: all 0.15s ease;
  }
  .btn-heal { background: linear-gradient(135deg, #2563eb, #f97316); color: #fff; border: none; }
  .btn-heal:hover { filter: brightness(1.1); transform: translateY(-1px); }
  .btn-sec { background: var(--panel-2); color: var(--text); }
  .btn-sec:hover { border-color: var(--cobalt); }
  .stages-grid {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-bottom: 22px;
  }
  .stage-card {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; padding: 20px 22px; position: relative; overflow: hidden;
  }
  .stage-card.failed { border-left: 5px solid var(--red); }
  .stage-card.passed { border-left: 5px solid var(--green); }
  .stage-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
  .stage-name { font-size: 20px; font-weight: 800; font-family: 'Cascadia Code', monospace; }
  .badge { padding: 5px 12px; border-radius: 999px; font-size: 13px; font-weight: 800; }
  .badge-failed { background: rgba(239,68,68,0.22); color: #fca5a5; }
  .badge-passed { background: rgba(34,197,94,0.22); color: #86efac; }
  .stage-meta { color: var(--muted); font-size: 14px; margin-bottom: 10px; font-family: 'Cascadia Code', monospace; }
  .stage-detail {
    background: #081020; border: 1px solid #1a2d50; border-radius: 10px;
    padding: 12px 14px; font-size: 14px; font-family: 'Cascadia Code', monospace;
    color: #e2e8f0; line-height: 1.45;
  }
  .main-grid { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 20px; }
  .card {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; padding: 20px 22px;
  }
  .card h2 {
    font-size: 18px; font-weight: 800; margin-bottom: 14px;
    display: flex; align-items: center; gap: 10px; color: #dbeafe;
  }
  .finding {
    background: #091224; border: 1px solid #1d3258; border-radius: 10px;
    padding: 14px 16px; margin-bottom: 12px;
  }
  .finding-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
  .rc-tag {
    background: rgba(249,115,22,0.18); color: #fdba74; border: 1px solid rgba(249,115,22,0.5);
    padding: 3px 10px; border-radius: 6px; font-size: 13px; font-weight: 800;
    font-family: 'Cascadia Code', monospace;
  }
  .rc-tag.resolved {
    background: rgba(20,184,166,0.18); color: #5eead4; border-color: rgba(20,184,166,0.5);
  }
  .finding-file { color: #93c5fd; font-family: 'Cascadia Code', monospace; font-size: 13px; }
  .finding-sig { color: #fca5a5; font-family: 'Cascadia Code', monospace; font-size: 13px; margin: 5px 0; }
  .finding-fix { color: #cbd5e1; font-size: 14px; }
  .trace-row {
    background: #091224; border: 1px solid #1b2f54; border-radius: 9px;
    padding: 10px 14px; margin-bottom: 9px; font-family: 'Cascadia Code', monospace; font-size: 13px;
  }
  .trace-tool { color: #60a5fa; font-weight: 700; }
  .trace-status { color: #2dd4bf; font-weight: 700; margin-left: 8px; }
  .trace-summary { color: #e2e8f0; margin-top: 4px; }
  .snap-box {
    background: #091224; border: 1px solid #1b2f54; border-radius: 10px;
    padding: 12px 14px; margin-bottom: 14px; font-family: 'Cascadia Code', monospace; font-size: 13px;
  }
  .pm-box {
    background: rgba(20,184,166,0.1); border: 1px solid rgba(20,184,166,0.45);
    border-radius: 10px; padding: 14px 16px; margin-top: 12px; font-size: 14px;
  }
  .footer {
    margin-top: 18px; text-align: right; color: var(--muted); font-size: 13px;
  }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>Pipe<span>Healer</span> — CI/CD Diagnostics &amp; Self-Healing Control Room</h1>
      <p>Emmanuel Corels Academy · MCP Stdio Diagnostics Server · billing-service-ci</p>
    </div>
    <div class="controls">
      <div id="build-pill" class="build-pill pill-failed">BUILD #408 FAILED (0/3)</div>
      <button id="btn-heal" class="btn-heal" onclick="triggerHeal()">Trigger Self-Heal</button>
      <button id="btn-rollback" class="btn-sec" onclick="triggerRollback()">Rollback Snapshot</button>
      <button id="btn-reset" class="btn-sec" onclick="triggerReset()">Reset #408</button>
    </div>
  </div>

  <div id="stages-grid" class="stages-grid"></div>

  <div class="main-grid">
    <div class="card">
      <h2>Root-Cause Log Inspector (build_408_failed.log)</h2>
      <div id="findings-list"></div>
      <div id="postmortem-panel"></div>
    </div>
    <div class="card">
      <h2>Atomic Rollback Snapshots &amp; MCP Tool Trace</h2>
      <div id="snapshots-panel"></div>
      <div id="trace-list"></div>
    </div>
  </div>

  <div class="footer">Emmanuel Corels Academy · Agentic AI Engineer: The Complete AI Agents &amp; MCP Course</div>

<script>
async function fetchState() {
  const r = await fetch('/api/state');
  render(await r.json());
}
async function triggerHeal() {
  const btn = document.getElementById('btn-heal');
  btn.textContent = 'Self-Healing via MCP...';
  btn.disabled = true;
  const r = await fetch('/api/self-heal', { method: 'POST' });
  render(await r.json());
  btn.textContent = 'Trigger Self-Heal';
  btn.disabled = false;
}
async function triggerRollback() {
  const r = await fetch('/api/rollback', { method: 'POST' });
  render(await r.json());
}
async function triggerReset() {
  const r = await fetch('/api/reset', { method: 'POST' });
  render(await r.json());
}

function render(data) {
  const run = data.live_run;
  const isGreen = run.overall_status === 'GREEN';
  const pill = document.getElementById('build-pill');
  pill.className = 'build-pill ' + (isGreen ? 'pill-green' : 'pill-failed');
  pill.textContent = 'BUILD #' + run.build_id + ' ' + run.overall_status + ' (' + run.stages_passed + '/' + run.stages_total + ')';

  document.getElementById('stages-grid').innerHTML = run.stages.map(function(s) {
    const ok = s.status === 'PASSED';
    return '<div class="stage-card ' + (ok ? 'passed' : 'failed') + '">' +
      '<div class="stage-head">' +
        '<div class="stage-name">' + s.stage + '</div>' +
        '<span class="badge ' + (ok ? 'badge-passed' : 'badge-failed') + '">' + s.status + '</span>' +
      '</div>' +
      '<div class="stage-meta">exit_code=' + s.exit_code + ' · duration=' + s.duration_s + 's' + (s.error_code ? ' · ' + s.error_code : '') + '</div>' +
      '<div class="stage-detail">' + s.detail + '</div>' +
    '</div>';
  }).join('');

  document.getElementById('findings-list').innerHTML = data.diagnosis.findings.map(function(f) {
    return '<div class="finding">' +
      '<div class="finding-top">' +
        '<span class="rc-tag ' + (isGreen ? 'resolved' : '') + '">' + (isGreen ? 'FIXED · ' : '') + f.root_cause + '</span>' +
        '<span class="finding-file">' + f.file + ' (exit=' + f.exit_code + ')</span>' +
      '</div>' +
      '<div class="finding-sig">' + f.signature + '</div>' +
      '<div class="finding-fix">Patch: ' + f.remediation + '</div>' +
    '</div>';
  }).join('');

  const pm = data.postmortem;
  document.getElementById('postmortem-panel').innerHTML = pm ? (
    '<div class="pm-box">' +
      '<strong>Incident Postmortem Recorded (' + pm.incident_id + ')</strong><br/>' +
      'Status: <b>' + pm.status + '</b> · MTTR: <b>' + pm.mttr_seconds + 's</b> · Snapshot: <code>' + pm.rollback_snapshot_id + '</code><br/>' +
      'Artifacts: <code>' + pm.json_path + '</code> &amp; <code>' + pm.markdown_path + '</code>' +
    '</div>'
  ) : '';

  const snaps = data.snapshots || [];
  document.getElementById('snapshots-panel').innerHTML = snaps.length ? (
    '<div class="snap-box">' +
      '<div style="color:#93c5fd;font-weight:700;margin-bottom:6px;">Latest Atomic Snapshot (.snapshots/)</div>' +
      '<div>ID: <span style="color:#fdba74">' + snaps[0].snapshot_id + '</span></div>' +
      '<div>Files: ' + snaps[0].files.join(', ') + ' · Created: ' + snaps[0].created_at + '</div>' +
    '</div>'
  ) : '<div class="snap-box" style="color:#94a3b8;">No snapshots yet — click Trigger Self-Heal to create an atomic backup before patching.</div>';

  const trace = data.trace || [];
  document.getElementById('trace-list').innerHTML = trace.slice(-6).map(function(t) {
    return '<div class="trace-row">' +
      '<span class="trace-tool">' + t.tool + '</span>' +
      '<span class="trace-status">[' + t.status + ']</span>' +
      '<div class="trace-summary">' + t.summary + '</div>' +
    '</div>';
  }).join('');
}

fetchState();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(HTML_PAGE)
