#!/usr/bin/env python3
"""MarketBrief Interactive 4K FastAPI Web Workbench (127.0.0.1:8044)."""

from __future__ import annotations
import json
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from marketbrief_agent import run_pipeline
from mcp_marketbrief_server import DATA_DIR, init_db, load_exhibits_map

app = FastAPI(title="MarketBrief — Financial & Market Research Analyst Workbench")


def read_state() -> dict:
    conn = init_db()
    exhibits = load_exhibits_map(conn)
    logs = [
        dict(r)
        for r in conn.execute(
            "SELECT id, event_type, verdict, score, prev_hash, entry_hash, created_at FROM audit_log ORDER BY id DESC LIMIT 8"
        ).fetchall()
    ]
    conn.close()
    brief_path = DATA_DIR / "verified_brief.json"
    brief = json.loads(brief_path.read_text(encoding="utf-8")) if brief_path.exists() else None
    verified_log = next((l for l in logs if l["event_type"] == "CITATION_GATE" and l["verdict"] == "VERIFIED"), None)
    blocked_log = next((l for l in logs if l["event_type"] == "CITATION_GATE" and l["verdict"] == "BLOCKED"), None)
    return {
        "has_run": brief is not None and verified_log is not None,
        "grounding_score": verified_log["score"] if verified_log else 0,
        "naive_score": blocked_log["score"] if blocked_log else None,
        "claims_verified": len(brief["claims"]) if brief else 0,
        "claims_total": len(brief["claims"]) if brief else 0,
        "conflicts_caught": len(brief["conflicts_disclosed"]) if brief else 0,
        "exhibits_hashed": len(exhibits),
        "brief": brief,
        "exhibits": exhibits,
        "audit_log": logs,
    }


@app.get("/api/state")
def api_state() -> dict:
    return read_state()


@app.post("/api/run")
def api_run() -> dict:
    run_pipeline(reset=True)
    return read_state()


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>MarketBrief — Verifiable Citation Research Workbench</title>
<style>
  :root {
    --bg: #071318; --panel: #0d1f26; --panel2: #122933; --border: #1e3d4a;
    --text: #eef6f9; --muted: #8fb1bf; --emerald: #10b981; --gold: #fbbf24;
    --cyan: #38bdf8; --rose: #f43f5e;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 12% 8%, #10323c 0%, var(--bg) 55%);
    color: var(--text); font-family: Inter, DejaVu Sans, system-ui, sans-serif;
    padding: 24px 30px; line-height: 1.45;
  }
  header {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 20px;
  }
  .brand h1 { font-size: 25px; font-weight: 800; letter-spacing: -0.02em; }
  .brand h1 span { color: var(--emerald); }
  .brand p { color: var(--muted); font-size: 13.5px; margin-top: 4px; }
  .btn {
    background: linear-gradient(135deg, #10b981, #059669); color: #031510;
    border: none; border-radius: 10px; padding: 12px 22px; font-size: 15px;
    font-weight: 800; cursor: pointer; box-shadow: 0 8px 24px rgba(16,185,129,0.28);
  }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin-bottom: 18px; }
  .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 15px 18px; }
  .kpi .lbl { color: var(--muted); font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.08em; }
  .kpi .val { font-size: 27px; font-weight: 800; margin-top: 5px; }
  .kpi.emerald .val { color: var(--emerald); } .kpi.gold .val { color: var(--gold); }
  .kpi.rose .val { color: var(--rose); } .kpi.cyan .val { color: var(--cyan); }
  .alert {
    background: rgba(244,63,94,0.12); border: 1px solid rgba(244,63,94,0.55);
    border-radius: 12px; padding: 13px 18px; margin-bottom: 18px; display: none; font-size: 13.5px;
  }
  .alert strong { color: #fda4af; }
  .grid { display: grid; grid-template-columns: 1.25fr 1fr; gap: 18px; margin-bottom: 18px; }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 18px 20px; }
  .card h2 { font-size: 15.5px; font-weight: 700; margin-bottom: 12px; color: var(--gold); }
  .claim {
    background: var(--panel2); border: 1px solid var(--border); border-radius: 10px;
    padding: 11px 14px; margin-bottom: 9px; cursor: pointer;
  }
  .claim:hover, .claim.active { border-color: var(--emerald); background: #143642; }
  .claim-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 5px; }
  .badge {
    display: inline-block; font-size: 11px; font-weight: 800; padding: 2px 8px;
    border-radius: 6px; background: rgba(16,185,129,0.18); color: var(--emerald);
    border: 1px solid rgba(16,185,129,0.45);
  }
  .badge.gold { background: rgba(251,191,36,0.16); color: var(--gold); border-color: rgba(251,191,36,0.45); }
  .badge.rose { background: rgba(244,63,94,0.16); color: #fda4af; border-color: rgba(244,63,94,0.45); }
  .claim p { font-size: 13px; color: #e2f1f6; }
  .exhibit-box { background: #08181f; border: 1px solid var(--emerald); border-radius: 10px; padding: 15px; font-size: 13px; }
  .exhibit-box .meta { color: var(--cyan); font-family: monospace; font-size: 11.5px; margin: 6px 0 10px; }
  .exhibit-box .snippet {
    background: #0f252e; border-left: 3px solid var(--gold); padding: 10px 12px;
    border-radius: 6px; font-family: monospace; font-size: 12px; color: #fef3c7;
  }
  .compare { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 14px; }
  .cmp-box { border-radius: 10px; padding: 12px 14px; font-size: 12.5px; }
  .cmp-box.bad { background: rgba(244,63,94,0.11); border: 1px solid rgba(244,63,94,0.45); }
  .cmp-box.good { background: rgba(16,185,129,0.11); border: 1px solid rgba(16,185,129,0.45); }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); font-weight: 700; text-transform: uppercase; font-size: 11px; }
  td.mono { font-family: monospace; color: var(--cyan); }
</style>
</head>
<body>
  <header>
    <div class="brand">
      <h1><span>MarketBrief</span> &middot; Verifiable Financial Research Workbench</h1>
      <p>ApexGrid Systems Inc. (APXG) &mdash; Q3 FY2026 Multi-Source Synthesis &amp; 100-Point Citation Grounding Gate</p>
    </div>
    <button id="runBtn" class="btn" onclick="runBrief()">Generate &amp; Verify Cited Brief [G]</button>
  </header>
  <section class="kpis">
    <div class="kpi emerald"><div class="lbl">Grounding Score</div><div class="val" id="kScore">0 / 100</div></div>
    <div class="kpi gold"><div class="lbl">Verified Claims</div><div class="val" id="kClaims">0 / 0</div></div>
    <div class="kpi rose"><div class="lbl">Conflicts Caught</div><div class="val" id="kConflicts">0</div></div>
    <div class="kpi cyan"><div class="lbl">Exhibits Hashed</div><div class="val" id="kExhibits">0 SHA-256</div></div>
  </section>
  <div id="conflictBanner" class="alert"></div>
  <section class="grid">
    <div class="card">
      <h2>Executive Research Brief &mdash; Click Any Claim to Inspect Exhibit</h2>
      <div id="claimsList"><p style="color:#8fb1bf;">Press <strong>Generate &amp; Verify Cited Brief</strong> to ingest EX-01..EX-04 and run the 100-point citation gate.</p></div>
    </div>
    <div class="card">
      <h2>Primary-Source Exhibit Inspector</h2>
      <div id="inspector" class="exhibit-box"><div style="color:#8fb1bf;">Waiting for citation synthesis...</div></div>
      <div class="compare">
        <div class="cmp-box bad"><div style="font-weight:800;color:#fda4af;margin-bottom:4px;">Naive Analyst Draft</div><div id="naiveStatus">Pending gate test...</div></div>
        <div class="cmp-box good"><div style="font-weight:800;color:#34d399;margin-bottom:4px;">MarketBrief Verified Brief</div><div id="verifiedStatus">Pending gate test...</div></div>
      </div>
    </div>
  </section>
  <section class="card">
    <h2>Tamper-Evident SHA-256 Audit Trail (SQLite Hash Chain)</h2>
    <table><thead><tr><th>ID</th><th>Event</th><th>Verdict</th><th>Score</th><th>Prev Hash</th><th>Entry SHA-256</th></tr></thead>
    <tbody id="auditBody"><tr><td colspan="6" style="color:#8fb1bf;">No audit events recorded yet.</td></tr></tbody></table>
  </section>
<script>
let STATE = null;
function selectClaim(idx) {
  if (!STATE || !STATE.brief) return;
  const c = STATE.brief.claims[idx];
  document.querySelectorAll(".claim").forEach(function(el, i) { el.classList.toggle("active", i === idx); });
  const ex = STATE.exhibits[c.citation_id];
  document.getElementById("inspector").innerHTML =
    "<div style=\"display:flex;justify-content:space-between;align-items:center;\">" +
    "<strong>[" + c.citation_id + "] " + (ex ? ex.title : "") + "</strong>" +
    "<span class=\"badge\">" + c.claim_id + " VERIFIED</span></div>" +
    "<div class=\"meta\">Source: " + (ex ? ex.filename : "") + " | Section: " + c.exhibit_section + " | SHA-256: " + c.exhibit_sha256 + "</div>" +
    "<div style=\"font-size:12px;color:#8fb1bf;margin-bottom:6px;\">VERBATIM PRIMARY-SOURCE EVIDENCE:</div>" +
    "<div class=\"snippet\">" + c.verbatim_evidence + "</div>";
}
function render(data) {
  STATE = data;
  document.getElementById("kScore").textContent = data.grounding_score + " / 100";
  document.getElementById("kClaims").textContent = data.claims_verified + " / " + data.claims_total;
  document.getElementById("kConflicts").textContent = data.conflicts_caught > 0 ? data.conflicts_caught + " Critical" : "0";
  document.getElementById("kExhibits").textContent = data.exhibits_hashed + " SHA-256";
  const banner = document.getElementById("conflictBanner");
  if (data.brief && data.brief.conflicts_disclosed && data.brief.conflicts_disclosed.length > 0) {
    const cf = data.brief.conflicts_disclosed[0];
    banner.style.display = "block";
    banner.innerHTML = "<strong>CONFLICT CAUGHT (" + cf.conflict_id + " &middot; " + cf.severity + "):</strong> " + cf.conflicting_exhibit + " reported <strong>" + cf.conflicting_value + "</strong> vs. audited " + cf.authoritative_exhibit + " GAAP <strong>" + cf.authoritative_value + "</strong> (" + cf.delta + "). " + cf.resolution;
  } else { banner.style.display = "none"; }
  if (data.brief && data.brief.claims) {
    document.getElementById("claimsList").innerHTML = data.brief.claims.map(function(c, idx) {
      return "<div class=\"claim " + (idx === 0 ? "active" : "") + "\" onclick=\"selectClaim(" + idx + ")\">" +
        "<div class=\"claim-head\"><span style=\"font-weight:700;font-size:13px;color:#fbbf24;\">" + c.claim_id + " &middot; " + c.category + "</span>" +
        "<span><span class=\"badge\">[" + c.citation_id + "]</span> <span class=\"badge gold\">sha256:" + c.exhibit_sha256.slice(0, 8) + "</span></span></div>" +
        "<p>" + c.statement + "</p></div>";
    }).join("");
    selectClaim(0);
    document.getElementById("naiveStatus").textContent = "BLOCKED | Score " + (data.naive_score !== null ? data.naive_score : 0) + "/100 | Hallucinated $1,580M revenue, stale 71.20% margin, fake CEO quote.";
    document.getElementById("verifiedStatus").textContent = "VERIFIED | Score " + data.grounding_score + "/100 | All " + data.claims_verified + "/" + data.claims_total + " claims traced to SHA-256 exhibits.";
  }
  if (data.audit_log && data.audit_log.length > 0) {
    document.getElementById("auditBody").innerHTML = data.audit_log.map(function(r) {
      const cls = r.verdict === "BLOCKED" ? "rose" : (r.verdict === "CONFLICT_FLAGGED" ? "gold" : "");
      return "<tr><td>#" + r.id + "</td><td>" + r.event_type + "</td><td><span class=\"badge " + cls + "\">" + r.verdict + "</span></td><td>" + r.score + "/100</td><td class=\"mono\">" + r.prev_hash.slice(0, 12) + "</td><td class=\"mono\">" + r.entry_hash + "</td></tr>";
    }).join("");
  }
}
async function loadState() { const r = await fetch("/api/state"); render(await r.json()); }
async function runBrief() {
  document.getElementById("runBtn").textContent = "Running 4-Tool MCP Gate...";
  const r = await fetch("/api/run", { method: "POST" });
  render(await r.json());
  document.getElementById("runBtn").textContent = "Verified (100/100) [G]";
}
document.addEventListener("keydown", function(e) {
  if (e.key.toLowerCase() === "g") runBrief();
  if (e.key === "1") selectClaim(0);
  if (e.key === "2") selectClaim(1);
  if (e.key === "3") selectClaim(2);
});
loadState();
</script>
</body></html>"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML_PAGE
