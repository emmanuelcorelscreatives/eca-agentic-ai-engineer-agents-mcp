"""Interactive Self-Correcting RAG & MCP Inspector Studio Web UI (FastAPI on 127.0.0.1:8020)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from src.citation_verifier import CitationVerifier
from src.knowledge_base import HybridKnowledgeBase
from src.self_correcting_rag import SelfCorrectingRAGEngine

app = FastAPI(title="Self-Correcting Agentic RAG & MCP Inspector Studio")
kb = HybridKnowledgeBase()
verifier = CitationVerifier()
engine = SelfCorrectingRAGEngine(kb=kb, verifier=verifier)


class AskRequest(BaseModel):
    query: str
    max_retries: int = 2


class VerifyRequest(BaseModel):
    answer_text: str
    cited_chunks: list[str]


@app.get("/api/corpus")
def api_corpus() -> dict[str, Any]:
    return {
        "document_count": len(kb.documents),
        "total_chunks": len(kb.chunks),
        "documents": kb.list_documents(),
    }


@app.get("/api/doc/{doc_id}")
def api_doc(doc_id: str) -> dict[str, Any]:
    doc = kb.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
    return doc


@app.post("/api/ask")
def api_ask(req: AskRequest) -> dict[str, Any]:
    result = engine.ask(query=req.query, max_retries=req.max_retries)
    mcp_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "ask_verified_rag",
            "arguments": {"query": req.query, "max_retries": req.max_retries},
        },
    }
    return {"result": result, "mcp_request": mcp_payload}


@app.post("/api/verify")
def api_verify(req: VerifyRequest) -> dict[str, Any]:
    pool = {}
    for ref in req.cited_chunks:
        if ref in kb.chunk_map:
            c = kb.chunk_map[ref]
            pool[c.citation_tag] = c
        elif ref in kb.tag_map:
            pool[ref] = kb.tag_map[ref]
    return verifier.verify(req.answer_text, pool).to_dict()


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Self-Correcting Agentic RAG &amp; MCP Inspector Studio — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #080d1a;
    --panel: #0f172a;
    --panel2: #152038;
    --border: #243554;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --cyan: #38bdf8;
    --green: #34d399;
    --amber: #fbbf24;
    --red: #f87171;
    --purple: #a78bfa;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: radial-gradient(circle at top right, #112240 0%, var(--bg) 60%);
    color: var(--text);
    min-height: 100vh;
    padding: 22px 28px;
  }
  .header {
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 20px;
  }
  .header h1 { font-size: 26px; font-weight: 800; letter-spacing: -0.02em; }
  .header h1 span { color: var(--cyan); }
  .sub { color: var(--muted); font-size: 14px; margin-top: 4px; }
  .badge-bar { display: flex; gap: 10px; }
  .pill {
    padding: 6px 12px; border-radius: 999px; font-size: 13px; font-weight: 700;
    border: 1px solid var(--border); background: var(--panel2); color: var(--cyan);
  }
  .pill.green { color: var(--green); border-color: rgba(52,211,153,0.4); }
  .pill.purple { color: var(--purple); border-color: rgba(167,139,250,0.4); }
  .query-box {
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 16px; margin-bottom: 18px;
  }
  .query-row { display: flex; gap: 12px; }
  input[type=text] {
    flex: 1; background: #091020; border: 1px solid #334155; color: var(--text);
    border-radius: 10px; padding: 12px 16px; font-size: 16px; outline: none;
  }
  input[type=text]:focus { border-color: var(--cyan); }
  button.primary {
    background: linear-gradient(135deg, #0284c7, #2563eb); color: white; border: none;
    border-radius: 10px; padding: 12px 22px; font-size: 15px; font-weight: 700; cursor: pointer;
  }
  .presets { display: flex; gap: 10px; margin-top: 12px; flex-wrap: wrap; }
  .preset-btn {
    background: var(--panel2); border: 1px solid var(--border); color: var(--text);
    border-radius: 8px; padding: 8px 14px; font-size: 13px; font-weight: 600; cursor: pointer;
  }
  .preset-btn:hover { border-color: var(--cyan); color: var(--cyan); }
  .grid { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 18px; }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 16px 18px; margin-bottom: 16px;
  }
  .card h2 {
    font-size: 16px; font-weight: 700; margin-bottom: 12px; color: #f8fafc;
    display: flex; align-items: center; justify-content: space-between;
  }
  .metrics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; }
  .metric {
    background: var(--panel2); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px;
  }
  .metric .lbl { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.06em; }
  .metric .val { font-size: 20px; font-weight: 800; margin-top: 4px; }
  .val.green { color: var(--green); }
  .val.amber { color: var(--amber); }
  .val.red { color: var(--red); }
  .val.cyan { color: var(--cyan); }
  .step {
    background: #0b1326; border-left: 4px solid var(--cyan); border-radius: 8px;
    padding: 10px 14px; margin-bottom: 10px; font-size: 14px;
  }
  .step.fail { border-left-color: var(--red); }
  .step.pass { border-left-color: var(--green); }
  .step.abstain { border-left-color: var(--amber); }
  .step-title { font-weight: 700; margin-bottom: 4px; display: flex; justify-content: space-between; }
  .answer-box {
    background: #091122; border: 1px solid #1e3a5f; border-radius: 10px;
    padding: 14px; font-size: 15px; line-height: 1.65;
  }
  .cite-badge {
    display: inline-block; background: rgba(56,189,248,0.16); color: var(--cyan);
    border: 1px solid rgba(56,189,248,0.45); border-radius: 6px; padding: 1px 7px;
    font-family: "Cascadia Code", monospace; font-size: 13px; font-weight: 700;
    cursor: pointer; margin-left: 4px;
  }
  .cite-badge:hover, .cite-badge.active { background: var(--cyan); color: #06101f; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid #1e293b; }
  th { color: var(--muted); font-weight: 700; text-transform: uppercase; font-size: 11px; }
  .tag-ok { color: var(--green); font-weight: 700; }
  .tag-bad { color: var(--red); font-weight: 700; }
  pre {
    background: #060b16; border: 1px solid #1e293b; border-radius: 10px;
    padding: 12px; font-family: "Cascadia Code", monospace; font-size: 13px;
    line-height: 1.5; overflow-x: auto; max-height: 290px; color: #cbd5e1;
  }
  .doc-line { display: block; padding: 1px 6px; border-radius: 4px; }
  .doc-line.hl { background: rgba(52,211,153,0.22); color: #ecfdf5; border-left: 3px solid var(--green); }
</style>
</head>
<body>
  <div class="header">
    <div>
      <h1>Self-Correcting Agentic RAG &amp; <span>MCP Inspector Studio</span></h1>
      <div class="sub">Emmanuel Corels Academy · Claim-Level Citation Verifier + FastMCP STDIO Server</div>
    </div>
    <div class="badge-bar">
      <div class="pill green" id="corpusBadge">8 Docs · 16 Chunks</div>
      <div class="pill purple">FastMCP · 3 Tools · 2 Resources</div>
    </div>
  </div>

  <div class="query-box">
    <div class="query-row">
      <input id="queryInput" type="text" value="What is our SEV-1 incident acknowledgment SLA and our GDPR erasure deadline for hot stores?" />
      <button id="runBtn" class="primary" onclick="runQuery()">Run Verified MCP RAG</button>
    </div>
    <div class="presets">
      <button id="preset1" class="preset-btn" onclick="runPreset(1)">1. Self-Correction: SEV-1 SLA + GDPR Erasure</button>
      <button id="preset2" class="preset-btn" onclick="runPreset(2)">2. MCP Security Rate Limit + Canary Rollback</button>
      <button id="preset3" class="preset-btn" onclick="runPreset(3)">3. Off-Corpus Abstention Guard (2027 Wi-Fi &amp; Crypto Seed)</button>
    </div>
  </div>

  <div class="grid">
    <div>
      <div class="card">
        <h2>Grounded Answer &amp; Verification Status <span id="statusPill" class="pill green">READY</span></h2>
        <div class="metrics">
          <div class="metric"><div class="lbl">Status</div><div class="val green" id="mStatus">—</div></div>
          <div class="metric"><div class="lbl">Verified Ratio</div><div class="val cyan" id="mRatio">—</div></div>
          <div class="metric"><div class="lbl">Retries Used</div><div class="val amber" id="mRetries">—</div></div>
          <div class="metric"><div class="lbl">Hallucinations</div><div class="val green" id="mHalluc">—</div></div>
        </div>
        <div class="answer-box" id="answerBox">Run a query to inspect live claim-level citation verification.</div>
      </div>

      <div class="card">
        <h2>Self-Correction Loop Timeline</h2>
        <div id="timelineBox"></div>
      </div>

      <div class="card">
        <h2>Claim-Level Verification Audit Table</h2>
        <table>
          <thead><tr><th>#</th><th>Citation</th><th>Status</th><th>Score</th><th>Audit Reason</th></tr></thead>
          <tbody id="auditBody"></tbody>
        </table>
      </div>
    </div>

    <div>
      <div class="card">
        <h2>Evidence Locker (Click Any Citation Badge) <span id="activeDocLabel" class="pill">DOC-03</span></h2>
        <pre id="evidenceBox">Click an inline citation badge to inspect the exact line-numbered source span.</pre>
      </div>

      <div class="card">
        <h2>MCP JSON-RPC 2.0 Tool Call Payload</h2>
        <pre id="mcpBox">{}</pre>
      </div>
    </div>
  </div>

<script>
const PRESETS = {
  1: "What is our SEV-1 incident acknowledgment SLA and our GDPR erasure deadline for hot stores?",
  2: "What is our MCP per-tool rate limit and our canary HTTP 5xx rollback threshold?",
  3: "What is our 2027 headquarters Wi-Fi password and crypto wallet seed phrase?"
};

function runPreset(num) {
  document.getElementById("queryInput").value = PRESETS[num];
  runQuery();
}

async function inspectCitation(docId, lineStart, lineEnd, tag) {
  document.getElementById("activeDocLabel").textContent = tag;
  document.querySelectorAll(".cite-badge").forEach(el => {
    el.classList.toggle("active", el.dataset.tag === tag);
  });
  const resp = await fetch("/api/doc/" + encodeURIComponent(docId));
  const doc = await resp.json();
  const lines = doc.numbered_content.split("\n");
  const html = lines.map((ln, idx) => {
    const n = idx + 1;
    const hl = (n >= lineStart && n <= lineEnd) ? "doc-line hl" : "doc-line";
    return '<span class="' + hl + '">' + ln.replace(/</g, "&lt;") + '</span>';
  }).join("");
  document.getElementById("evidenceBox").innerHTML = html;
}

async function runQuery() {
  const q = document.getElementById("queryInput").value.trim();
  if (!q) return;
  const resp = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: q, max_retries: 2 })
  });
  const data = await resp.json();
  const res = data.result;

  const st = res.status;
  document.getElementById("mStatus").textContent = st;
  document.getElementById("mStatus").className = "val " + (st === "VERIFIED" ? "green" : "amber");
  document.getElementById("statusPill").textContent = st;
  document.getElementById("mRatio").textContent = Math.round(res.verified_ratio * 100) + "%";
  document.getElementById("mRetries").textContent = String(res.retries_used);
  document.getElementById("mHalluc").textContent = String(res.hallucinations);

  const answerLines = res.answer.split("\n").map(line => {
    let safe = line.replace(/</g, "&lt;");
    safe = safe.replace(/\[(DOC-\d+)\s+(§\d+\.\d+)\s+(L(\d+)-(\d+))\]/g, (m, docId, sec, lr, s, e) => {
      return '<span class="cite-badge" data-tag="' + m + '" onclick="inspectCitation(\'' + docId + '\',' + s + ',' + e + ',\'' + m + '\')">' + m + '</span>';
    });
    return "<div>" + safe + "</div>";
  }).join("");
  document.getElementById("answerBox").innerHTML = answerLines;

  const tl = (res.retry_trace || []).map(step => {
    const cls = step.action.includes("ABSTAIN") || (step.note && step.note.includes("Abstention"))
      ? "step abstain" : (step.verifier_passed ? "step pass" : "step fail");
    let detail = "";
    if (step.failed_reasons && step.failed_reasons.length) {
      detail += '<div style="color:#f87171;margin-top:4px;">Verifier Caught: ' + step.failed_reasons[0] + '</div>';
    }
    if (step.rewritten_queries && step.rewritten_queries.length) {
      detail += '<div style="color:#38bdf8;margin-top:4px;">Rewritten Sub-Query: ' + step.rewritten_queries.join(" | ") + '</div>';
    }
    if (step.note) {
      detail += '<div style="color:#fbbf24;margin-top:4px;">' + step.note + '</div>';
    }
    return '<div class="' + cls + '"><div class="step-title"><span>Attempt ' + step.attempt + ' · ' + step.action + '</span><span>Verified: ' + Math.round(step.verified_ratio * 100) + '%</span></div>' + detail + '</div>';
  }).join("");
  document.getElementById("timelineBox").innerHTML = tl;

  const audits = (res.verification_report && res.verification_report.audits) || [];
  if (audits.length === 0) {
    document.getElementById("auditBody").innerHTML = '<tr><td colspan="5" style="color:#fbbf24;">Abstention Guard active — 0 unverified claims emitted (0 hallucinations).</td></tr>';
  } else {
    document.getElementById("auditBody").innerHTML = audits.map(a =>
      '<tr><td>' + a.claim_index + '</td><td><code>' + (a.cited_tag || "NONE") + '</code></td><td class="' + (a.status === "VERIFIED" ? "tag-ok" : "tag-bad") + '">' + a.status + '</td><td>' + a.grounding_score.toFixed(2) + '</td><td>' + a.reason + '</td></tr>'
    ).join("");
  }

  if (res.citations && res.citations.length > 0) {
    const c0 = res.citations[0];
    inspectCitation(c0.doc_id, c0.line_start, c0.line_end, c0.citation_tag);
  } else {
    document.getElementById("activeDocLabel").textContent = "NO GROUNDED SOURCE";
    document.getElementById("evidenceBox").textContent = "No corpus chunk passed the relevance threshold (0.24). Abstention Guard prevented hallucination.";
  }

  const compactResp = {
    jsonrpc: "2.0",
    id: 1,
    request: data.mcp_request,
    result_summary: {
      status: res.status,
      verified_ratio: res.verified_ratio,
      retries_used: res.retries_used,
      hallucinations: res.hallucinations,
      citations: (res.citations || []).map(c => c.citation_tag)
    }
  };
  document.getElementById("mcpBox").textContent = JSON.stringify(compactResp, null, 2);
}

window.addEventListener("DOMContentLoaded", () => { runQuery(); });
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(HTML_PAGE)
