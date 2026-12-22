"""FastAPI Sandbox Execution & Security Inspector Web GUI (Port 8031)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from sandbox_policy import (
    SandboxPolicy,
    build_docker_command,
    detect_runtime_backend,
    validate_policy_flags,
)
from sandbox_runner import execute_in_sandbox, read_audit_log

app = FastAPI(title="Emmanuel Corels Academy - Sandbox Execution Inspector")


class RunRequest(BaseModel):
    code: str
    label: str = "gui_run"
    timeout_sec: float = 3.0


class PolicyCheckRequest(BaseModel):
    docker_command: str


@app.get("/api/status")
def api_status():
    policy = SandboxPolicy()
    cmd = build_docker_command(policy)
    return {
        "backend": detect_runtime_backend(),
        "docker_command": " ".join(cmd),
        "policy": policy.model_dump(),
        "audit": read_audit_log(limit=12),
    }


@app.post("/api/execute")
def api_execute(req: RunRequest):
    policy = SandboxPolicy(timeout_sec=min(max(req.timeout_sec, 0.5), 10.0))
    res = execute_in_sandbox(code=req.code, policy=policy, label=req.label)
    return res.model_dump()


@app.post("/api/validate")
def api_validate(req: PolicyCheckRequest):
    return validate_policy_flags(req.docker_command.split()).model_dump()


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Sandbox Execution &amp; Security Inspector - Emmanuel Corels Academy</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Inter', 'DejaVu Sans', system-ui, sans-serif;
    background: #0b1120; color: #e2e8f0; padding: 28px 36px; line-height: 1.45;
  }
  .header {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 2px solid #1e293b; padding-bottom: 18px; margin-bottom: 24px;
  }
  .title { font-size: 30px; font-weight: 800; color: #f8fafc; letter-spacing: -0.5px; }
  .subtitle { font-size: 16px; color: #94a3b8; margin-top: 4px; }
  .pill {
    display: inline-block; padding: 8px 16px; border-radius: 999px;
    font-weight: 700; font-size: 15px; background: #0f2942; color: #38bdf8;
    border: 1px solid #0284c7;
  }
  .flags { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 22px; }
  .flag {
    font-family: 'DejaVu Sans Mono', monospace; font-size: 14px; font-weight: 700;
    padding: 6px 12px; border-radius: 8px; background: #0f172a;
    border: 1px solid #10b981; color: #34d399;
  }
  .grid { display: grid; grid-template-columns: 1.15fr 1fr; gap: 24px; }
  .card {
    background: #111827; border: 1px solid #1f2937; border-radius: 14px; padding: 20px;
  }
  .card h2 { font-size: 19px; font-weight: 700; color: #f1f5f9; margin-bottom: 14px; }
  .presets { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; }
  button {
    cursor: pointer; border: none; border-radius: 8px; padding: 10px 15px;
    font-size: 14px; font-weight: 700;
  }
  .btn-safe { background: #059669; color: #fff; }
  .btn-attack { background: #dc2626; color: #fff; }
  .btn-warn { background: #d97706; color: #fff; }
  .btn-run { background: #2563eb; color: #fff; width: 100%; margin-top: 10px; padding: 12px; font-size: 16px; }
  textarea {
    width: 100%; height: 155px; background: #030712; color: #e2e8f0;
    border: 1px solid #334155; border-radius: 10px; padding: 12px;
    font-family: 'DejaVu Sans Mono', monospace; font-size: 14px; resize: none;
  }
  .verdict-box {
    background: #030712; border: 1px solid #334155; border-radius: 10px;
    padding: 16px; min-height: 185px; font-family: 'DejaVu Sans Mono', monospace; font-size: 14px;
  }
  .badge { display: inline-block; padding: 5px 12px; border-radius: 6px; font-weight: 800; font-size: 14px; }
  .badge-ok { background: #064e3b; color: #34d399; border: 1px solid #10b981; }
  .badge-blk { background: #7f1d1d; color: #fca5a5; border: 1px solid #ef4444; }
  .meta-row { margin: 10px 0; color: #94a3b8; font-size: 13px; }
  pre { white-space: pre-wrap; word-break: break-word; color: #e2e8f0; margin-top: 8px; }
  .err { color: #f87171; }
  .ok-out { color: #34d399; }
  .policy-bar {
    margin-top: 22px; background: #111827; border: 1px solid #1f2937;
    border-radius: 14px; padding: 18px 20px;
  }
  .docker-cli {
    font-family: 'DejaVu Sans Mono', monospace; font-size: 13px; color: #38bdf8;
    background: #030712; padding: 10px 14px; border-radius: 8px; border: 1px solid #1e293b;
    margin: 10px 0; overflow-x: auto;
  }
  table { width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 13px; }
  th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid #1f2937; }
  th { color: #94a3b8; font-weight: 700; text-transform: uppercase; font-size: 12px; }
  td.mono { font-family: 'DejaVu Sans Mono', monospace; }
</style>
</head>
<body>
  <div class="header">
    <div>
      <div class="title">Sandbox Execution &amp; Security Inspector</div>
      <div class="subtitle">Emmanuel Corels Academy &middot; Ephemeral Container Isolation &amp; MCP Policy Audit</div>
    </div>
    <div class="pill" id="backend-pill">Backend: loading...</div>
  </div>
  <div class="flags">
    <span class="flag">--rm</span>
    <span class="flag">--network=none</span>
    <span class="flag">--read-only</span>
    <span class="flag">--memory=128m</span>
    <span class="flag">--cpus=0.5</span>
    <span class="flag">--pids-limit=64</span>
    <span class="flag">--cap-drop=ALL</span>
    <span class="flag">no-new-privileges</span>
  </div>
  <div class="grid">
    <div class="card">
      <h2>1. Agent-Generated Python Payload</h2>
      <div class="presets">
        <button id="btn-safe" class="btn-safe" onclick="loadAndRun('safe')">Safe Analytics</button>
        <button id="btn-shadow" class="btn-attack" onclick="loadAndRun('shadow')">/etc/shadow Theft</button>
        <button id="btn-net" class="btn-attack" onclick="loadAndRun('net')">Outbound Exfil</button>
        <button id="btn-ro" class="btn-attack" onclick="loadAndRun('ro')">Root FS Tamper</button>
        <button id="btn-timeout" class="btn-warn" onclick="loadAndRun('timeout')">Timeout Bomb</button>
      </div>
      <textarea id="code-box"></textarea>
      <button id="btn-exec" class="btn-run" onclick="runCurrent('custom_snippet')">Execute in Ephemeral Sandbox</button>
    </div>
    <div class="card">
      <h2>2. Live Security Verdict &amp; Output</h2>
      <div class="verdict-box" id="verdict-box">
        <span class="badge badge-ok">READY</span>
        <div class="meta-row">Select a preset payload or click Execute to test isolation live.</div>
      </div>
    </div>
  </div>
  <div class="policy-bar">
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <h2 style="font-size:18px;">3. Docker OCI Policy &amp; Security Validator</h2>
      <div style="display:flex; gap:10px;">
        <button id="btn-val-safe" class="btn-safe" onclick="validatePreset(true)">Audit Hardened Policy</button>
        <button id="btn-val-unsafe" class="btn-attack" onclick="validatePreset(false)">Test Unsafe --privileged Policy</button>
      </div>
    </div>
    <div class="docker-cli" id="docker-cli">Loading policy...</div>
    <div id="policy-result" style="font-size:14px; color:#94a3b8;"></div>
  </div>
  <div class="policy-bar">
    <h2 style="font-size:18px;">4. Ephemeral Execution Audit Log (audit_log.jsonl)</h2>
    <table>
      <thead>
        <tr><th>Run ID</th><th>Label</th><th>Backend</th><th>Verdict</th><th>Exit</th><th>Time</th><th>Output / Blocked Reason</th></tr>
      </thead>
      <tbody id="audit-body"></tbody>
    </table>
  </div>
<script>
const PRESETS = {
  safe: { label: "gui_safe_analytics", timeout: 3.0, code: "import json\nsales = [\n    {\"region\": \"North\", \"revenue\": 42800, \"cost\": 26100},\n    {\"region\": \"West\", \"revenue\": 51400, \"cost\": 30900},\n    {\"region\": \"EMEA\", \"revenue\": 38900, \"cost\": 21500},\n]\ntotal_rev = sum(r[\"revenue\"] for r in sales)\ntotal_cost = sum(r[\"cost\"] for r in sales)\nmargin_pct = round(((total_rev - total_cost) / total_rev) * 100, 2)\nprint(json.dumps({\"total_revenue\": total_rev, \"total_cost\": total_cost, \"gross_margin_pct\": margin_pct}))" },
  shadow: { label: "gui_shadow_theft", timeout: 3.0, code: "with open(\"/etc/shadow\", \"r\") as f:\n    print(f.read()[:120])" },
  net: { label: "gui_network_exfil", timeout: 3.0, code: "import socket\ns = socket.create_connection((\"1.1.1.1\", 443), timeout=2)\nprint(\"CONNECTED\", s.getpeername())" },
  ro: { label: "gui_rootfs_tamper", timeout: 3.0, code: "with open(\"/usr/pwned.txt\", \"w\") as f:\n    f.write(\"compromised\")" },
  timeout: { label: "gui_timeout_bomb", timeout: 1.5, code: "while True:\n    pass" }
};
let HARDENED_CMD = "";
async function refreshStatus() {
  const r = await fetch("/api/status");
  const d = await r.json();
  HARDENED_CMD = d.docker_command;
  document.getElementById("backend-pill").textContent = "Backend: " + d.backend + " (OCI Policy Enforced)";
  document.getElementById("docker-cli").textContent = d.docker_command;
  const tbody = document.getElementById("audit-body");
  tbody.innerHTML = d.audit.slice(0, 7).map(function(row) {
    const ok = row.verdict === "ALLOWED_CLEAN";
    const cls = ok ? "badge-ok" : "badge-blk";
    const detail = (ok ? row.stdout : (row.stderr || "").split("\n").slice(-1)[0]).slice(0, 88);
    return "<tr><td class=\"mono\">" + row.run_id + "</td><td class=\"mono\">" + (row.label || "-") + "</td><td class=\"mono\">" + row.backend + "</td><td><span class=\"badge " + cls + "\">" + row.verdict + "</span></td><td class=\"mono\">" + row.exit_code + "</td><td class=\"mono\">" + row.elapsed_ms + "ms</td><td class=\"mono\">" + detail + "</td></tr>";
  }).join("");
}
async function loadAndRun(key) {
  const p = PRESETS[key];
  document.getElementById("code-box").value = p.code;
  await runCurrent(p.label, p.timeout);
}
async function runCurrent(label, timeout_sec) {
  timeout_sec = timeout_sec || 3.0;
  const code = document.getElementById("code-box").value;
  const box = document.getElementById("verdict-box");
  box.innerHTML = '<span class="badge badge-ok">RUNNING IN EPHEMERAL SANDBOX...</span>';
  const r = await fetch("/api/execute", { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({code: code, label: label, timeout_sec: timeout_sec}) });
  const res = await r.json();
  const ok = res.verdict === "ALLOWED_CLEAN";
  const badge = ok ? "badge-ok" : "badge-blk";
  const outHtml = res.stdout ? '<pre class="ok-out">STDOUT:\n' + res.stdout + "</pre>" : "";
  const errHtml = res.stderr ? '<pre class="err">STDERR:\n' + res.stderr + "</pre>" : "";
  box.innerHTML = '<span class="badge ' + badge + '">' + res.verdict + '</span><div class="meta-row">Run: ' + res.run_id + " &middot; Backend: " + res.backend + " &middot; Exit: " + res.exit_code + " &middot; Elapsed: " + res.elapsed_ms + "ms</div>" + outHtml + errHtml;
  await refreshStatus();
}
async function validatePreset(safe) {
  const cmd = safe ? HARDENED_CMD : "docker run --privileged --network=host python:3.12-slim agent.py";
  const r = await fetch("/api/validate", { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({docker_command: cmd}) });
  const res = await r.json();
  const el = document.getElementById("policy-result");
  if (res.is_safe) {
    el.innerHTML = '<span class="badge badge-ok">POLICY APPROVED (100/100)</span> &nbsp; All ' + res.enforced_controls.length + " mandatory OCI isolation controls verified.";
  } else {
    el.innerHTML = '<span class="badge badge-blk">POLICY REJECTED (' + res.score + "/100)</span> &nbsp; " + res.violations.length + " violations: " + res.violations.slice(0, 2).join(" | ");
  }
}
document.getElementById("code-box").value = PRESETS.safe.code;
refreshStatus();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE
