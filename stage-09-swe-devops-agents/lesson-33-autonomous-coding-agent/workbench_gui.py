#!/usr/bin/env python3
"""CodeMedic Live Coding Agent Workbench & Diff Inspector GUI (FastAPI on port 8033)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from coding_agent import LAST_RUN_FILE, run_self_repair
from mcp_code_server import _run_pytest_suite_impl
from reset_bugs import reset_target_repo

app = FastAPI(title="CodeMedic — Autonomous Coding Agent Workbench")


def get_current_state() -> dict[str, Any]:
    live_test = _run_pytest_suite_impl("test_suite.py")
    last_run = (
        json.loads(LAST_RUN_FILE.read_text(encoding="utf-8"))
        if LAST_RUN_FILE.exists()
        else None
    )
    return {
        "live_test": {
            "passed": live_test["passed"],
            "failed": live_test["failed"],
            "total": live_test["total"],
            "summary": live_test["summary"],
            "passing_tests": live_test["passing_tests"],
            "failing_tests": live_test["failing_tests"],
        },
        "last_run": last_run,
    }


@app.get("/api/status")
def api_status() -> dict[str, Any]:
    return get_current_state()


@app.post("/api/reset")
def api_reset() -> dict[str, Any]:
    reset_target_repo()
    if LAST_RUN_FILE.exists():
        LAST_RUN_FILE.unlink()
    return get_current_state()


@app.post("/api/repair")
async def api_repair() -> dict[str, Any]:
    await run_self_repair(verbose=False)
    return get_current_state()


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>CodeMedic — Autonomous Coding Agent Workbench</title>
<style>
  :root {
    --bg: #080d18;
    --panel: #0f172a;
    --panel-2: #152038;
    --border: #243352;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --teal: #14b8a6;
    --emerald: #10b981;
    --amber: #f59e0b;
    --red: #f43f5e;
    --cyan: #38bdf8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #0f2933 0%, var(--bg) 52%);
    color: var(--text);
    font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
    padding: 26px 32px;
    min-height: 100vh;
  }
  .topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: linear-gradient(90deg, #0f172a, #102432);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 18px 26px;
    margin-bottom: 22px;
    box-shadow: 0 12px 32px rgba(0,0,0,0.35);
  }
  .brand h1 { font-size: 28px; font-weight: 800; letter-spacing: -0.4px; }
  .brand h1 span { color: var(--teal); }
  .brand p { color: var(--muted); font-size: 14px; margin-top: 4px; }
  .controls { display: flex; align-items: center; gap: 14px; }
  .badge {
    padding: 9px 16px;
    border-radius: 999px;
    font-weight: 700;
    font-size: 14px;
    letter-spacing: 0.4px;
  }
  .badge-pass { background: rgba(16,185,129,0.16); color: #34d399; border: 1px solid #10b981; }
  .badge-fail { background: rgba(244,63,94,0.16); color: #fb7185; border: 1px solid #f43f5e; }
  button {
    border: none;
    border-radius: 10px;
    padding: 11px 20px;
    font-size: 14px;
    font-weight: 700;
    cursor: pointer;
    transition: transform 0.12s ease, opacity 0.12s ease;
  }
  button:hover { transform: translateY(-1px); }
  .btn-reset { background: #1e293b; color: #f8fafc; border: 1px solid #475569; }
  .btn-repair { background: linear-gradient(135deg, #14b8a6, #10b981); color: #041311; }
  .grid-main {
    display: grid;
    grid-template-columns: 1.05fr 1.35fr;
    gap: 20px;
    margin-bottom: 20px;
  }
  .grid-bottom {
    display: grid;
    grid-template-columns: 1.1fr 0.9fr;
    gap: 20px;
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 20px 22px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.28);
  }
  .card-title {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 14px;
    font-size: 16px;
    font-weight: 700;
    color: #f8fafc;
  }
  .card-title span.sub { font-size: 12px; color: var(--muted); font-weight: 500; }
  .timeline { display: flex; flex-direction: column; gap: 9px; max-height: 430px; overflow-y: auto; }
  .t-row {
    display: grid;
    grid-template-columns: 38px 140px 150px 84px 1fr;
    gap: 10px;
    align-items: center;
    background: var(--panel-2);
    border: 1px solid #1e2e4d;
    border-radius: 10px;
    padding: 9px 12px;
    font-size: 13px;
  }
  .t-seq { font-weight: 800; color: var(--teal); font-family: monospace; }
  .t-step { font-weight: 700; color: #f8fafc; }
  .t-tool { font-family: monospace; color: var(--cyan); font-size: 12px; }
  .t-detail { color: #cbd5e1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .pill {
    text-align: center;
    font-size: 11px;
    font-weight: 800;
    padding: 3px 8px;
    border-radius: 6px;
  }
  .pill-ok { background: rgba(16,185,129,0.18); color: #34d399; }
  .pill-fail { background: rgba(244,63,94,0.20); color: #fb7185; }
  .pill-warn { background: rgba(245,158,11,0.20); color: #fbbf24; }
  .pill-info { background: rgba(56,189,248,0.18); color: #38bdf8; }
  .tabs { display: flex; gap: 10px; margin-bottom: 12px; }
  .tab {
    padding: 7px 14px;
    border-radius: 8px;
    font-family: monospace;
    font-size: 13px;
    background: #16223b;
    color: var(--muted);
    border: 1px solid #26385c;
    cursor: pointer;
  }
  .tab.active { background: rgba(20,184,166,0.18); color: #5eead4; border-color: var(--teal); }
  .diff-box {
    background: #070b14;
    border: 1px solid #1e2e4d;
    border-radius: 12px;
    padding: 14px;
    font-family: 'Cascadia Code', 'Fira Code', monospace;
    font-size: 13px;
    line-height: 1.55;
    max-height: 365px;
    overflow: auto;
  }
  .diff-line { padding: 1px 8px; border-radius: 4px; white-space: pre; }
  .diff-add { background: rgba(16,185,129,0.16); color: #6ee7b7; }
  .diff-del { background: rgba(244,63,94,0.18); color: #fda4af; }
  .diff-hunk { color: #38bdf8; font-weight: 700; }
  .diff-meta { color: #94a3b8; }
  .diag-note {
    margin-bottom: 10px;
    padding: 9px 12px;
    border-radius: 8px;
    background: rgba(20,184,166,0.10);
    border-left: 3px solid var(--teal);
    font-size: 13px;
    color: #ccfbf1;
  }
  .compare { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .score-box {
    background: var(--panel-2);
    border: 1px solid #243352;
    border-radius: 12px;
    padding: 14px 16px;
  }
  .score-num { font-size: 32px; font-weight: 900; margin: 4px 0 10px; }
  .test-item { font-family: monospace; font-size: 12.5px; padding: 3px 0; }
  .guard-box {
    background: rgba(244,63,94,0.09);
    border: 1px solid rgba(244,63,94,0.45);
    border-radius: 12px;
    padding: 16px;
  }
  .guard-path { font-family: monospace; font-size: 15px; color: #fda4af; font-weight: 700; margin: 6px 0; }
  .guard-err { font-family: monospace; font-size: 13px; color: #fcd34d; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>Code<span>Medic</span> — Autonomous Coding Agent Workbench</h1>
      <p>Emmanuel Corels Academy · MCP stdio Codebase Server · Unified Diffs · Test-Driven Self-Repair</p>
    </div>
    <div class="controls">
      <div id="statusBadge" class="badge badge-fail">LOADING...</div>
      <button id="btnReset" class="btn-reset" onclick="doReset()">Reset Bugs</button>
      <button id="btnRepair" class="btn-repair" onclick="doRepair()">Run Self-Repair Loop</button>
    </div>
  </div>

  <div class="grid-main">
    <div class="card">
      <div class="card-title">
        <span>Autonomous Repair Timeline</span>
        <span class="sub" id="timelineMeta">MCP stdio · 4 Tools</span>
      </div>
      <div id="timeline" class="timeline"></div>
    </div>

    <div class="card">
      <div class="card-title">
        <span>Unified Patch Diff Inspector</span>
        <span class="sub" id="diffMeta">Atomic patch + rollback snapshot</span>
      </div>
      <div id="diffTabs" class="tabs"></div>
      <div id="diagNote" class="diag-note" style="display:none;"></div>
      <div id="diffBox" class="diff-box"><span style="color:#64748b">Click "Run Self-Repair Loop" to inspect generated patch diffs.</span></div>
    </div>
  </div>

  <div class="grid-bottom">
    <div class="card">
      <div class="card-title">
        <span>Before vs. After Pytest Verification</span>
        <span class="sub">target_repo/test_suite.py</span>
      </div>
      <div class="compare">
        <div class="score-box">
          <div style="font-size:12px;color:#94a3b8;font-weight:700;">BEFORE REPAIR (BASELINE)</div>
          <div id="beforeScore" class="score-num" style="color:#fb7185;">--</div>
          <div id="beforeList"></div>
        </div>
        <div class="score-box">
          <div style="font-size:12px;color:#94a3b8;font-weight:700;">AFTER REPAIR (LIVE SUITE)</div>
          <div id="afterScore" class="score-num" style="color:#34d399;">--</div>
          <div id="afterList"></div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span>Security Guardrail Audit Log</span>
        <span class="sub">Workspace Path Confinement</span>
      </div>
      <div id="guardLog">
        <div style="color:#64748b;font-size:13px;">No guardrail events recorded yet.</div>
      </div>
    </div>
  </div>

<script>
let activeDiffIdx = 0;
let cachedState = null;

function pillClass(st) {
  if (['PASS','APPLIED','OK'].includes(st)) return 'pill-ok';
  if (['FAIL','BLOCKED'].includes(st)) return 'pill-fail';
  if (['DRY_RUN','PROGRESS'].includes(st)) return 'pill-info';
  return 'pill-warn';
}

function renderDiff(idx) {
  activeDiffIdx = idx;
  const diffs = cachedState && cachedState.last_run ? (cachedState.last_run.diffs || []) : [];
  const tabsEl = document.getElementById('diffTabs');
  const boxEl = document.getElementById('diffBox');
  const diagEl = document.getElementById('diagNote');
  if (!diffs.length) {
    tabsEl.innerHTML = '';
    diagEl.style.display = 'none';
    boxEl.innerHTML = '<span style="color:#64748b">No patches applied yet. Run the Self-Repair Loop to generate unified diffs.</span>';
    return;
  }
  tabsEl.innerHTML = diffs.map((d, i) =>
    '<div class="tab ' + (i===idx?'active':'') + '" onclick="renderDiff(' + i + ')">' + d.file + '</div>'
  ).join('');
  const cur = diffs[idx] || diffs[0];
  diagEl.style.display = 'block';
  diagEl.textContent = 'Diagnosis: ' + cur.diagnosis + '  |  Snapshot: ' + cur.snapshot_id;
  boxEl.innerHTML = cur.diff.split('\\n').map(line => {
    let cls = 'diff-meta';
    if (line.startsWith('+') && !line.startsWith('+++')) cls = 'diff-add';
    else if (line.startsWith('-') && !line.startsWith('---')) cls = 'diff-del';
    else if (line.startsWith('@@')) cls = 'diff-hunk';
    const esc = line.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    return '<div class="diff-line ' + cls + '">' + (esc || ' ') + '</div>';
  }).join('');
}

function renderState(data) {
  cachedState = data;
  const live = data.live_test;
  const run = data.last_run;
  const badge = document.getElementById('statusBadge');
  if (live.failed === 0) {
    badge.className = 'badge badge-pass';
    badge.textContent = live.passed + '/' + live.total + ' TESTS PASSING';
  } else {
    badge.className = 'badge badge-fail';
    badge.textContent = live.passed + '/' + live.total + ' PASSING · ' + live.failed + ' FAILING';
  }

  const tlEl = document.getElementById('timeline');
  if (run && run.timeline && run.timeline.length) {
    document.getElementById('timelineMeta').textContent = run.timeline.length + ' MCP steps · ' + run.iterations + '/' + run.max_iterations + ' iterations';
    tlEl.innerHTML = run.timeline.map(r =>
      '<div class="t-row">' +
        '<div class="t-seq">#' + String(r.seq).padStart(2,'0') + '</div>' +
        '<div class="t-step">' + r.step + '</div>' +
        '<div class="t-tool">' + r.tool + '</div>' +
        '<div class="pill ' + pillClass(r.status) + '">' + r.status + '</div>' +
        '<div class="t-detail" title="' + r.detail + '">' + r.detail + '</div>' +
      '</div>'
    ).join('');
  } else {
    tlEl.innerHTML = '<div style="color:#64748b;font-size:13px;padding:12px;">Target repo is in buggy baseline state. Click "Run Self-Repair Loop" to start autonomous debugging.</div>';
  }

  const base = run ? run.baseline : live;
  document.getElementById('beforeScore').textContent = base.passed + '/' + base.total + ' Passed';
  document.getElementById('beforeList').innerHTML =
    (base.failing_tests || []).map(t => '<div class="test-item" style="color:#fb7185;">FAIL  ' + t + '</div>').join('') +
    (base.passing_tests || []).slice(0,2).map(t => '<div class="test-item" style="color:#94a3b8;">PASS  ' + t + '</div>').join('');

  document.getElementById('afterScore').textContent = live.passed + '/' + live.total + ' Passed';
  document.getElementById('afterScore').style.color = live.failed === 0 ? '#34d399' : '#fb7185';
  document.getElementById('afterList').innerHTML =
    (live.failing_tests || []).map(t => '<div class="test-item" style="color:#fb7185;">FAIL  ' + t + '</div>').join('') +
    (live.passing_tests || []).map(t => '<div class="test-item" style="color:#34d399;">PASS  ' + t + '</div>').join('');

  const gEl = document.getElementById('guardLog');
  if (run && run.guardrail_events && run.guardrail_events.length) {
    gEl.innerHTML = run.guardrail_events.map(g =>
      '<div class="guard-box">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;">' +
          '<span class="pill pill-fail">' + g.status + '</span>' +
          '<span style="font-size:12px;color:#94a3b8;font-family:monospace;">' + g.tool + ' · ' + g.duration_ms + 'ms</span>' +
        '</div>' +
        '<div class="guard-path">Attempted path: ' + g.attempted_path + '</div>' +
        '<div class="guard-err">' + g.error + '</div>' +
      '</div>'
    ).join('');
  } else {
    gEl.innerHTML = '<div style="color:#64748b;font-size:13px;">Workspace confinement active (root: target_repo/). Run repair to audit traversal protection.</div>';
  }

  renderDiff(0);
}

async function fetchStatus() {
  const res = await fetch('/api/status');
  renderState(await res.json());
}
async function doReset() {
  const res = await fetch('/api/reset', { method: 'POST' });
  renderState(await res.json());
}
async function doRepair() {
  const btn = document.getElementById('btnRepair');
  btn.textContent = 'Repairing...';
  const res = await fetch('/api/repair', { method: 'POST' });
  renderState(await res.json());
  btn.textContent = 'Run Self-Repair Loop';
}

fetchStatus();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML_PAGE
