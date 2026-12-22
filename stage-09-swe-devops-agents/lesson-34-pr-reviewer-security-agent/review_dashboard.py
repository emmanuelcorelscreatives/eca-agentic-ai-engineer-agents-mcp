#!/usr/bin/env python3
"""SentinelPR Live PR Review & Security Triage Dashboard (FastAPI on port 8034)."""

import json
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pr_reviewer_agent import review_pull_request, STATE_FILE

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title="SentinelPR Security Triage Dashboard")


def _load_diff_text(diff_path: str) -> str:
    p = (BASE_DIR / diff_path).resolve()
    return p.read_text(encoding="utf-8") if p.exists() else ""


def _load_sarif() -> dict:
    p = BASE_DIR / "reports" / "review_report.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@app.get("/api/state")
async def get_state():
    if not STATE_FILE.exists():
        state = await review_pull_request("PR-142-vulnerable", "sample_pr/pr_142.diff")
    else:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return JSONResponse({
        "state": state,
        "diff_text": _load_diff_text(state["diff_path"]),
        "sarif": _load_sarif(),
    })


@app.post("/api/scan/{mode}")
async def run_scan(mode: str):
    if mode == "fixed":
        state = await review_pull_request("PR-142-remediated", "sample_pr/pr_142_fixed.diff")
    else:
        state = await review_pull_request("PR-142-vulnerable", "sample_pr/pr_142.diff")
    return JSONResponse({
        "state": state,
        "diff_text": _load_diff_text(state["diff_path"]),
        "sarif": _load_sarif(),
    })


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>SentinelPR — PR Security Triage Dashboard</title>
<style>
  :root {
    --bg: #0a0d14;
    --panel: #111622;
    --panel-alt: #161d2e;
    --border: #243047;
    --text: #eef2f8;
    --muted: #94a3b8;
    --crimson: #ef4444;
    --amber: #f59e0b;
    --cyan: #38bdf8;
    --emerald: #10b981;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 18% 0%, #1c1320 0%, #0a0d14 48%, #080b11 100%);
    color: var(--text);
    font-family: "Inter", "DejaVu Sans", system-ui, sans-serif;
    padding: 20px 26px 28px;
    line-height: 1.45;
  }
  .topbar {
    display: flex; align-items: center; justify-content: space-between;
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; padding: 14px 20px; margin-bottom: 16px;
  }
  .brand { display: flex; align-items: center; gap: 14px; }
  .shield-icon {
    width: 42px; height: 42px; border-radius: 10px;
    background: linear-gradient(135deg, #dc2626, #f59e0b);
    display: flex; align-items: center; justify-content: center;
    font-weight: 900; font-size: 20px; color: #fff;
    box-shadow: 0 0 20px rgba(239,68,68,0.35);
  }
  .brand h1 { font-size: 21px; font-weight: 800; letter-spacing: -0.02em; }
  .brand p { font-size: 13px; color: var(--muted); }
  .controls { display: flex; align-items: center; gap: 10px; }
  button {
    border: none; border-radius: 9px; padding: 10px 16px;
    font-size: 13.5px; font-weight: 700; cursor: pointer;
    transition: transform 0.12s ease, opacity 0.15s ease;
  }
  button:hover { transform: translateY(-1px); }
  .btn-vuln { background: linear-gradient(135deg, #dc2626, #b91c1c); color: #fff; }
  .btn-fixed { background: linear-gradient(135deg, #059669, #10b981); color: #fff; }
  .gate-pill {
    padding: 9px 16px; border-radius: 999px; font-size: 13.5px; font-weight: 800;
    letter-spacing: 0.03em; border: 1.5px solid;
  }
  .gate-blocked { background: rgba(239,68,68,0.16); color: #fca5a5; border-color: #ef4444; }
  .gate-passed { background: rgba(16,185,129,0.16); color: #6ee7b7; border-color: #10b981; }

  .kpi-row {
    display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin-bottom: 16px;
  }
  .kpi {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 12px; padding: 12px 16px;
  }
  .kpi .label { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }
  .kpi .val { font-size: 26px; font-weight: 800; margin-top: 4px; }
  .kpi .sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .c-red { color: #f87171; }
  .c-amber { color: #fbbf24; }
  .c-cyan { color: #38bdf8; }
  .c-green { color: #34d399; }

  .main-grid {
    display: grid; grid-template-columns: 1.08fr 1fr; gap: 16px; margin-bottom: 16px;
  }
  .card {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; overflow: hidden; display: flex; flex-direction: column;
  }
  .card-hd {
    background: var(--panel-alt); border-bottom: 1px solid var(--border);
    padding: 11px 16px; display: flex; justify-content: space-between; align-items: center;
  }
  .card-hd h2 { font-size: 14.5px; font-weight: 700; }
  .card-hd span { font-size: 12px; color: var(--cyan); font-family: monospace; }

  .diff-box {
    padding: 12px 14px; font-family: "Cascadia Code", "DejaVu Sans Mono", monospace;
    font-size: 12.2px; overflow-y: auto; max-height: 410px; background: #0c101a;
  }
  .dline { white-space: pre; padding: 1.5px 8px; border-radius: 4px; }
  .d-head { color: #38bdf8; font-weight: 700; margin-top: 6px; }
  .d-hunk { color: #a78bfa; }
  .d-add { color: #86efac; background: rgba(16,185,129,0.08); }
  .d-vuln { color: #fecaca; background: rgba(239,68,68,0.22); border-left: 3px solid #ef4444; font-weight: 700; }

  .findings-list { padding: 12px 14px; display: flex; flex-direction: column; gap: 10px; max-height: 410px; overflow-y: auto; }
  .f-card {
    background: var(--panel-alt); border: 1px solid var(--border);
    border-left: 4px solid var(--crimson); border-radius: 10px; padding: 10px 13px;
  }
  .f-card.HIGH { border-left-color: #f97316; }
  .f-card.MEDIUM { border-left-color: #eab308; }
  .f-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 5px; }
  .badges { display: flex; align-items: center; gap: 7px; }
  .sev {
    font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 999px;
  }
  .sev-CRITICAL { background: rgba(239,68,68,0.22); color: #fca5a5; }
  .sev-HIGH { background: rgba(249,115,22,0.22); color: #fdba74; }
  .sev-MEDIUM { background: rgba(234,179,8,0.22); color: #fde047; }
  .cwe { font-size: 11.5px; font-family: monospace; color: #38bdf8; font-weight: 700; }
  .loc { font-size: 12px; font-family: monospace; color: var(--muted); }
  .f-msg { font-size: 13px; color: var(--text); margin-bottom: 5px; }
  .f-fix {
    font-size: 11.8px; font-family: "Cascadia Code", monospace;
    background: #0a1019; border: 1px solid #1e293b; border-radius: 6px;
    padding: 5px 8px; color: #6ee7b7;
  }
  .pass-banner {
    background: rgba(16,185,129,0.12); border: 1.5px solid #10b981;
    border-radius: 12px; padding: 24px 18px; text-align: center;
  }
  .pass-banner h3 { color: #34d399; font-size: 19px; margin-bottom: 6px; }
  .pass-banner p { color: #cbd5e1; font-size: 13.5px; }

  .bottom-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .trace-table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  .trace-table th, .trace-table td {
    padding: 8px 12px; border-bottom: 1px solid #1e293b; text-align: left;
  }
  .trace-table th { color: var(--muted); font-size: 11px; text-transform: uppercase; }
  .tool-name { color: #38bdf8; font-family: monospace; font-weight: 700; }
  .sarif-pre {
    padding: 12px 14px; font-family: "Cascadia Code", monospace;
    font-size: 11.5px; color: #cbd5e1; background: #0c101a;
    max-height: 195px; overflow-y: auto; white-space: pre;
  }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <div class="shield-icon">S</div>
      <div>
        <h1>SentinelPR — Security Static-Analysis &amp; Merge Gate</h1>
        <p>Emmanuel Corels Academy · Real 4-Tool MCP PR Reviewer (stdio)</p>
      </div>
    </div>
    <div class="controls">
      <button id="btnScanVuln" class="btn-vuln" onclick="triggerScan('vulnerable')">Scan Vulnerable PR #142</button>
      <button id="btnScanFixed" class="btn-fixed" onclick="triggerScan('fixed')">Scan Remediated PR #142</button>
      <div id="gatePill" class="gate-pill gate-blocked">BLOCKED · REQUEST_CHANGES</div>
    </div>
  </div>

  <div class="kpi-row">
    <div class="kpi"><div class="label">Audit Score</div><div id="kScore" class="val c-red">15/100</div><div id="kPolicy" class="sub">Policy: block CRITICAL, HIGH</div></div>
    <div class="kpi"><div class="label">Critical (CWE-798)</div><div id="kCrit" class="val c-red">1</div><div class="sub">Hardcoded secrets</div></div>
    <div class="kpi"><div class="label">High (CWE-89 / 78)</div><div id="kHigh" class="val c-amber">2</div><div class="sub">SQLi &amp; Command Injection</div></div>
    <div class="kpi"><div class="label">Medium (CWE-400)</div><div id="kMed" class="val c-amber">1</div><div class="sub">Missing HTTP timeout</div></div>
    <div class="kpi"><div class="label">Files Scanned</div><div id="kFiles" class="val c-cyan">2</div><div id="kDiffPath" class="sub">sample_pr/pr_142.diff</div></div>
  </div>

  <div class="main-grid">
    <div class="card">
      <div class="card-hd"><h2>Live Pull Request Diff Viewer</h2><span id="diffLabel">PR-142-vulnerable</span></div>
      <div id="diffBox" class="diff-box"></div>
    </div>
    <div class="card">
      <div class="card-hd"><h2>Inline Security Findings &amp; Remediation Patches</h2><span id="findingsLabel">4 findings</span></div>
      <div id="findingsList" class="findings-list"></div>
    </div>
  </div>

  <div class="bottom-grid">
    <div class="card">
      <div class="card-hd"><h2>MCP Tool Call Trace (stdio)</h2><span>4 tools connected</span></div>
      <table class="trace-table">
        <thead><tr><th>Step</th><th>MCP Tool</th><th>Result Summary</th></tr></thead>
        <tbody id="traceBody"></tbody>
      </table>
    </div>
    <div class="card">
      <div class="card-hd"><h2>SARIF 2.1.0 Audit Report (reports/review_report.json)</h2><span id="sarifBadge">JSON</span></div>
      <pre id="sarifPre" class="sarif-pre"></pre>
    </div>
  </div>

<script>
function esc(s) {
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}

function render(payload) {
  const st = payload.state;
  const c = st.scan.counts;
  const g = st.gate;

  const pill = document.getElementById("gatePill");
  if (g.gate_status === "BLOCKED") {
    pill.className = "gate-pill gate-blocked";
    pill.textContent = "BLOCKED · " + g.decision;
  } else {
    pill.className = "gate-pill gate-passed";
    pill.textContent = "PASSED · " + g.decision;
  }

  const kScore = document.getElementById("kScore");
  kScore.textContent = g.audit_score + "/100";
  kScore.className = "val " + (g.audit_score >= 80 ? "c-green" : "c-red");

  document.getElementById("kCrit").textContent = c.CRITICAL;
  document.getElementById("kHigh").textContent = c.HIGH;
  document.getElementById("kMed").textContent = c.MEDIUM;
  document.getElementById("kFiles").textContent = st.scan.files_scanned.length;
  document.getElementById("kDiffPath").textContent = st.diff_path;
  document.getElementById("diffLabel").textContent = st.pr_id;
  document.getElementById("findingsLabel").textContent = c.total + " finding(s)";

  const vulnSnippets = new Set(st.scan.findings.map(f => f.snippet));
  const diffHtml = payload.diff_text.split("\n").map(line => {
    let cls = "dline";
    if (line.startsWith("diff --git") || line.startsWith("+++") || line.startsWith("---")) cls += " d-head";
    else if (line.startsWith("@@")) cls += " d-hunk";
    else if (line.startsWith("+")) {
      const trimmed = line.slice(1).trim();
      cls += vulnSnippets.has(trimmed) ? " d-vuln" : " d-add";
    }
    return '<div class="' + cls + '">' + esc(line || " ") + '</div>';
  }).join("");
  document.getElementById("diffBox").innerHTML = diffHtml;

  const fl = document.getElementById("findingsList");
  if (st.scan.findings.length === 0) {
    fl.innerHTML = '<div class="pass-banner"><h3>All Static-Analysis Security Checks Passed</h3><p>Zero Critical, High, or Medium findings remain in PR #142. Merge Gate policy approved with an Audit Score of 100/100.</p></div>';
  } else {
    fl.innerHTML = st.scan.findings.map(f =>
      '<div class="f-card ' + f.severity + '">' +
        '<div class="f-top">' +
          '<div class="badges"><span class="sev sev-' + f.severity + '">' + f.severity + '</span><span class="cwe">' + f.cwe + '</span></div>' +
          '<span class="loc">' + esc(f.file) + ':' + f.line + '</span>' +
        '</div>' +
        '<div class="f-msg">' + esc(f.message) + '</div>' +
        '<div class="f-fix">Fix: ' + esc(f.remediation) + '</div>' +
      '</div>'
    ).join("");
  }

  document.getElementById("traceBody").innerHTML = st.trace.map((t, i) =>
    '<tr><td>' + (i+1) + '</td><td class="tool-name">' + esc(t.tool) + '</td><td>' + esc(t.summary) + '</td></tr>'
  ).join("");

  const sarifPreview = {
    version: payload.sarif.version,
    tool: payload.sarif.tool,
    pr_id: payload.sarif.pr_id,
    merge_gate: payload.sarif.merge_gate,
    counts: payload.sarif.counts,
    inline_comments_count: (payload.sarif.inline_comments || []).length,
  };
  document.getElementById("sarifPre").textContent = JSON.stringify(sarifPreview, null, 2);
}

async function loadState() {
  const res = await fetch("/api/state");
  render(await res.json());
}

async function triggerScan(mode) {
  const res = await fetch("/api/scan/" + mode, { method: "POST" });
  render(await res.json());
}

loadState();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse(HTML_PAGE)
