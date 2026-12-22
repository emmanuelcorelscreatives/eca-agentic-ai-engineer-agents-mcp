"""Dark-themed Production MCP Security & Rate-Limit Console UI."""


def render_console_html() -> str:
    return r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Production MCP Security &amp; Rate-Limit Console</title>
<style>
  :root {
    --bg: #070C18;
    --panel: #0F172A;
    --panel-2: #111C33;
    --border: #233354;
    --text: #F1F5F9;
    --muted: #94A3B8;
    --cyan: #38BDF8;
    --green: #22C55E;
    --amber: #F59E0B;
    --red: #EF4444;
    --purple: #A78BFA;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #112240 0%, var(--bg) 55%);
    color: var(--text);
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    padding: 28px 34px;
    min-height: 100vh;
  }
  .topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 20px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 24px;
  }
  .brand h1 { font-size: 30px; font-weight: 800; letter-spacing: -0.02em; color: #F8FAFC; }
  .brand p { font-size: 16px; color: var(--muted); margin-top: 4px; }
  .health-strip { display: flex; gap: 14px; align-items: center; }
  .pill {
    display: inline-flex; align-items: center; gap: 8px;
    padding: 10px 18px; border-radius: 999px; font-weight: 700; font-size: 15px;
    border: 1px solid var(--border); background: var(--panel);
  }
  .pill.ok { border-color: rgba(34,197,94,0.45); color: #86EFAC; background: rgba(34,197,94,0.12); }
  .pill.info { border-color: rgba(56,189,248,0.45); color: #7DD3FC; background: rgba(56,189,248,0.12); }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--green); box-shadow: 0 0 10px var(--green); }

  .grid { display: grid; grid-template-columns: 1.05fr 1.15fr; gap: 22px; }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 22px;
    box-shadow: 0 12px 30px rgba(0,0,0,0.35);
  }
  .card h2 { font-size: 20px; font-weight: 700; margin-bottom: 14px; color: #E2E8F0; display: flex; justify-content: space-between; align-items: center; }
  .sub { font-size: 14px; color: var(--muted); font-weight: 500; }

  .token-group { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 18px; }
  .token-btn {
    padding: 14px 12px; border-radius: 12px; border: 2px solid var(--border);
    background: var(--panel-2); color: var(--text); cursor: pointer; text-align: left;
    transition: all 0.15s ease;
  }
  .token-btn .t-title { font-size: 16px; font-weight: 700; display: block; }
  .token-btn .t-scope { font-size: 13px; color: var(--muted); margin-top: 4px; display: block; font-family: monospace; }
  .token-btn.active { border-color: var(--cyan); background: rgba(56,189,248,0.14); box-shadow: 0 0 0 3px rgba(56,189,248,0.18); }

  .actions { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin-bottom: 18px; }
  .act-btn {
    padding: 14px 16px; border-radius: 12px; border: 1px solid var(--border);
    font-size: 16px; font-weight: 700; cursor: pointer; color: #F8FAFC;
    background: #1E293B; transition: transform 0.1s ease, background 0.15s ease;
  }
  .act-btn:hover { background: #273549; }
  .act-btn.primary { background: linear-gradient(135deg, #0284C7, #0369A1); border-color: #38BDF8; }
  .act-btn.warn { background: linear-gradient(135deg, #D97706, #B45309); border-color: #F59E0B; }
  .act-btn.danger { background: linear-gradient(135deg, #DC2626, #991B1B); border-color: #EF4444; }
  .act-btn.subtle { background: #162033; color: #CBD5E1; }

  .meter-wrap { background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px; padding: 16px; margin-bottom: 18px; }
  .meter-top { display: flex; justify-content: space-between; font-size: 15px; font-weight: 700; margin-bottom: 10px; }
  .bar-bg { height: 14px; background: #1E293B; border-radius: 999px; overflow: hidden; }
  .bar-fill { height: 100%; width: 100%; background: linear-gradient(90deg, #22C55E, #38BDF8); transition: width 0.25s ease, background 0.25s ease; }

  .meta-box, .resp-box {
    background: #090F1D; border: 1px solid #1E2D4A; border-radius: 12px;
    padding: 14px 16px; font-family: "Cascadia Code", "DejaVu Sans Mono", monospace;
    font-size: 14px; line-height: 1.5; color: #CBD5E1; white-space: pre-wrap; word-break: break-word;
  }
  .status-badge {
    display: inline-block; padding: 5px 12px; border-radius: 8px;
    font-family: monospace; font-weight: 800; font-size: 16px;
  }
  .s-200 { background: rgba(34,197,94,0.18); color: #4ADE80; border: 1px solid rgba(34,197,94,0.5); }
  .s-401 { background: rgba(239,68,68,0.18); color: #F87171; border: 1px solid rgba(239,68,68,0.5); }
  .s-403 { background: rgba(245,158,11,0.18); color: #FBBF24; border: 1px solid rgba(245,158,11,0.5); }
  .s-429 { background: rgba(168,85,247,0.22); color: #C084FC; border: 1px solid rgba(168,85,247,0.55); }

  table { width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 14px; }
  th { text-align: left; color: var(--muted); font-weight: 600; padding: 10px 8px; border-bottom: 1px solid var(--border); }
  td { padding: 10px 8px; border-bottom: 1px solid rgba(35,51,84,0.55); font-family: monospace; }
  .dep-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 16px; }
  .dep-card { background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px; padding: 14px; }
  .dep-name { font-size: 15px; font-weight: 700; color: var(--cyan); }
  .dep-ver { font-size: 20px; font-weight: 800; margin-top: 4px; font-family: monospace; }
  .dep-st { font-size: 13px; color: #86EFAC; margin-top: 2px; }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <h1>Production MCP Security &amp; Rate-Limit Console</h1>
      <p>Streamable HTTP /mcp &middot; OAuth 2.1 Bearer Auth (401) &middot; Scoped Permissions (403) &middot; Sliding-Window Limiter (429)</p>
    </div>
    <div class="health-strip">
      <div class="pill ok" id="health-pill"><span class="dot"></span> /healthz: LOADING</div>
      <div class="pill info">Port 3016 &middot; 5 req / 60s</div>
    </div>
  </div>

  <div class="grid">
    <div class="col-left">
      <div class="card" style="margin-bottom:20px;">
        <h2>1. Select Caller Identity <span class="sub">Bearer Token &amp; Scopes</span></h2>
        <div class="token-group">
          <button class="token-btn active" id="tok-none" onclick="selectToken('none')">
            <span class="t-title">No Token</span>
            <span class="t-scope">anonymous (401)</span>
          </button>
          <button class="token-btn" id="tok-readonly" onclick="selectToken('readonly')">
            <span class="t-title">Read-Only Token</span>
            <span class="t-scope">mcp:read</span>
          </button>
          <button class="token-btn" id="tok-admin" onclick="selectToken('admin')">
            <span class="t-title">Admin Token</span>
            <span class="t-scope">mcp:read mcp:write</span>
          </button>
        </div>

        <div class="actions">
          <button class="act-btn primary" id="btn-read" onclick="callTool('get_deployment_status')">Call get_deployment_status</button>
          <button class="act-btn warn" id="btn-rollback" onclick="callTool('trigger_rollback')">Call trigger_rollback</button>
          <button class="act-btn danger" id="btn-burst" onclick="runBurst()">Run Burst Test (6x)</button>
          <button class="act-btn subtle" id="btn-reset" onclick="resetLimits()">Reset Limits &amp; State</button>
        </div>

        <div class="meter-wrap">
          <div class="meter-top">
            <span id="meter-label">Rate-Limit Quota (active token)</span>
            <span id="meter-val">5 / 5 remaining</span>
          </div>
          <div class="bar-bg"><div class="bar-fill" id="meter-bar"></div></div>
        </div>

        <h2>Latest HTTP Response <span id="resp-status" class="status-badge s-200">READY</span></h2>
        <div class="resp-box" id="resp-body">Select a token and invoke an MCP tool to inspect live HTTP status codes, headers, and JSON-RPC payloads.</div>
      </div>

      <div class="card">
        <h2>/.well-known/oauth-protected-resource <span class="sub">RFC 9728 Discovery</span></h2>
        <div class="meta-box" id="oauth-meta">Loading discovery document...</div>
      </div>
    </div>

    <div class="col-right">
      <div class="card" style="margin-bottom:20px;">
        <h2>Live Production Services State <span class="sub">Mutated by trigger_rollback</span></h2>
        <div class="dep-grid" id="dep-grid"></div>
      </div>

      <div class="card">
        <h2>Security &amp; Rate-Limit Audit Log <span class="sub">Real-time server decisions</span></h2>
        <table>
          <thead>
            <tr><th>Time</th><th>Subject</th><th>Tool / Gate</th><th>HTTP</th><th>Rem</th><th>Detail</th></tr>
          </thead>
          <tbody id="audit-body"></tbody>
        </table>
      </div>
    </div>
  </div>

<script>
let TOKENS = { readonly: "", admin: "" };
let CURRENT = "none";

function selectToken(mode) {
  CURRENT = mode;
  ["none", "readonly", "admin"].forEach(k => {
    document.getElementById("tok-" + k).classList.toggle("active", k === mode);
  });
  refreshState();
}

async function init() {
  const [h, m, t] = await Promise.all([
    fetch("/healthz").then(r => r.json()),
    fetch("/.well-known/oauth-protected-resource").then(r => r.json()),
    fetch("/api/demo-tokens").then(r => r.json()),
  ]);
  TOKENS = t;
  document.getElementById("health-pill").innerHTML = '<span class="dot"></span> /healthz: ' + h.status.toUpperCase() + ' (' + h.version + ')';
  document.getElementById("oauth-meta").textContent = JSON.stringify(m, null, 2);
  await refreshState();
}

async function callTool(toolName) {
  const headers = { "Content-Type": "application/json" };
  if (CURRENT === "readonly") headers["Authorization"] = "Bearer " + TOKENS.readonly;
  if (CURRENT === "admin") headers["Authorization"] = "Bearer " + TOKENS.admin;

  const payload = {
    jsonrpc: "2.0",
    id: Date.now(),
    method: "tools/call",
    params: { name: toolName, arguments: { service: "api-gateway", reason: "console security test" } }
  };
  const resp = await fetch("/mcp", { method: "POST", headers, body: JSON.stringify(payload) });
  const data = await resp.json();
  const statusEl = document.getElementById("resp-status");
  statusEl.textContent = "HTTP " + resp.status;
  statusEl.className = "status-badge s-" + resp.status;

  const hdrs = {};
  ["www-authenticate", "x-ratelimit-limit", "x-ratelimit-remaining", "retry-after"].forEach(h => {
    if (resp.headers.get(h)) hdrs[h] = resp.headers.get(h);
  });
  document.getElementById("resp-body").textContent =
    "Headers: " + JSON.stringify(hdrs, null, 2) + "\n\nBody:\n" + JSON.stringify(data, null, 2);
  await refreshState();
  return resp.status;
}

async function runBurst() {
  if (CURRENT === "none") selectToken("readonly");
  for (let i = 0; i < 6; i++) {
    await callTool("get_deployment_status");
    await new Promise(r => setTimeout(r, 220));
  }
}

async function resetLimits() {
  await fetch("/api/reset-limits", { method: "POST" });
  document.getElementById("resp-status").textContent = "RESET";
  document.getElementById("resp-status").className = "status-badge s-200";
  document.getElementById("resp-body").textContent = "Rate-limit buckets, deployments, and audit log reset.";
  await refreshState();
}

async function refreshState() {
  const st = await fetch("/api/audit").then(r => r.json());
  const subKey = CURRENT === "readonly" ? "analyst-readonly" : (CURRENT === "admin" ? "ops-admin" : null);
  const lim = (subKey && st.rate_limits[subKey]) ? st.rate_limits[subKey] : { used: 0, limit: st.limit_max, remaining: st.limit_max };
  document.getElementById("meter-label").textContent = "Rate-Limit Quota (" + (subKey || "anonymous") + ")";
  document.getElementById("meter-val").textContent = lim.remaining + " / " + lim.limit + " remaining";
  const pct = Math.max(0, Math.round((lim.remaining / lim.limit) * 100));
  const bar = document.getElementById("meter-bar");
  bar.style.width = pct + "%";
  bar.style.background = pct === 0 ? "#EF4444" : (pct <= 40 ? "#F59E0B" : "linear-gradient(90deg, #22C55E, #38BDF8)");

  const depGrid = document.getElementById("dep-grid");
  depGrid.innerHTML = Object.entries(st.deployments).map(([name, d]) =>
    '<div class="dep-card"><div class="dep-name">' + name + '</div>' +
    '<div class="dep-ver">' + d.version + '</div>' +
    '<div class="dep-st">status: ' + d.status + ' &middot; replicas: ' + d.replicas + '</div></div>'
  ).join("");

  const tbody = document.getElementById("audit-body");
  tbody.innerHTML = st.audit.slice(0, 10).map(row =>
    '<tr><td>' + row.ts + '</td><td>' + row.subject + '</td><td>' + row.tool + '</td>' +
    '<td><span class="status-badge s-' + row.status + '" style="font-size:12px;padding:2px 8px;">' + row.status + '</span></td>' +
    '<td>' + (row.remaining === null ? "-" : row.remaining) + '</td><td>' + row.detail + '</td></tr>'
  ).join("");
}

init();
</script>
</body>
</html>
"""
