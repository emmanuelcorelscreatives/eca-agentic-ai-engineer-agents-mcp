"""Interactive Hybrid Search & Agentic RAG Studio Web UI (FastAPI on 127.0.0.1:8019)."""

from __future__ import annotations

from dataclasses import asdict
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from src.hybrid_rag import AgenticRAGEngine, HybridRRFEngine

app = FastAPI(title="Hybrid & Agentic RAG Studio — Emmanuel Corels Academy")
hybrid_engine = HybridRRFEngine()
agentic_engine = AgenticRAGEngine(hybrid_engine)


class SearchRequest(BaseModel):
    query: str
    mode: str = "hybrid"
    top_k: int = 5


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "docs_indexed": len(hybrid_engine.documents), "rrf_k": hybrid_engine.rrf_k}


@app.get("/api/corpus")
def corpus() -> dict:
    return {
        "count": len(hybrid_engine.documents),
        "documents": [
            {"doc_id": d.doc_id, "title": d.title, "category": d.category, "tags": list(d.tags)}
            for d in hybrid_engine.documents
        ],
    }


@app.post("/api/search")
def search(req: SearchRequest) -> dict:
    q = req.query.strip()
    mode = req.mode.lower().strip()
    bm25_hits = [asdict(h) for h in hybrid_engine.search_bm25(q, top_k=req.top_k)]
    vec_hits = [asdict(h) for h in hybrid_engine.search_vector(q, top_k=req.top_k)]
    hybrid_hits = [asdict(h) for h in hybrid_engine.search_hybrid_rrf(q, top_k=req.top_k)]

    payload: dict = {
        "query": q,
        "mode": mode,
        "bm25_hits": bm25_hits,
        "vector_hits": vec_hits,
        "hybrid_hits": hybrid_hits,
    }
    if mode == "agentic":
        payload["classic"] = agentic_engine.run_classic_rag(q, top_k=2).to_dict()
        payload["agentic"] = agentic_engine.run_agentic_rag(q, top_k=2).to_dict()
    return payload


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Hybrid &amp; Agentic RAG Studio — Emmanuel Corels Academy</title>
<style>
  :root {
    --bg: #070d1a;
    --panel: #0f172a;
    --panel2: #162238;
    --border: #24344f;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --cyan: #38bdf8;
    --amber: #f59e0b;
    --green: #22c55e;
    --red: #ef4444;
    --purple: #a855f7;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Inter', 'DejaVu Sans', system-ui, sans-serif;
    background: radial-gradient(circle at top right, #10203a 0%, var(--bg) 60%);
    color: var(--text);
    padding: 26px 34px;
    min-height: 100vh;
  }
  .header {
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 20px;
  }
  .brand h1 { font-size: 32px; font-weight: 800; letter-spacing: -0.4px; }
  .brand h1 span { color: var(--cyan); }
  .brand p { color: var(--muted); font-size: 16px; margin-top: 4px; }
  .stats { display: flex; gap: 12px; }
  .pill {
    background: var(--panel2); border: 1px solid var(--border);
    padding: 8px 16px; border-radius: 999px; font-size: 15px; font-weight: 700; color: var(--cyan);
  }
  .controls {
    background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
    padding: 18px 20px; margin-bottom: 20px;
  }
  .search-row { display: flex; gap: 12px; margin-bottom: 14px; }
  .search-row input {
    flex: 1; background: #091122; border: 1px solid #334155; border-radius: 10px;
    padding: 14px 18px; color: #fff; font-size: 19px; outline: none;
  }
  .search-row input:focus { border-color: var(--cyan); }
  .btn {
    background: linear-gradient(135deg, #0284c7, #38bdf8); color: #04101f;
    border: none; border-radius: 10px; padding: 14px 26px; font-size: 17px;
    font-weight: 800; cursor: pointer;
  }
  .mode-row { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; }
  .modes, .presets { display: flex; gap: 8px; flex-wrap: wrap; }
  .mode-btn {
    background: var(--panel2); color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 9px 16px; font-size: 15px; font-weight: 700; cursor: pointer;
  }
  .mode-btn.active { background: #0ea5e9; color: #04101f; border-color: #38bdf8; }
  .preset-btn {
    background: #131f35; color: #cbd5e1; border: 1px solid #2b3f61;
    border-radius: 8px; padding: 7px 13px; font-size: 14px; cursor: pointer;
  }
  .preset-btn:hover { border-color: var(--amber); color: #fff; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 18px; }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 16px 18px;
  }
  .card.highlight { border-color: var(--cyan); box-shadow: 0 0 24px rgba(56, 189, 248, 0.14); }
  .card h2 {
    font-size: 19px; font-weight: 800; margin-bottom: 12px; display: flex;
    justify-content: space-between; align-items: center;
  }
  .tag { font-size: 13px; padding: 3px 10px; border-radius: 999px; font-weight: 700; }
  .tag-bm25 { background: rgba(245,158,11,0.18); color: var(--amber); }
  .tag-vec { background: rgba(168,85,247,0.18); color: var(--purple); }
  .tag-rrf { background: rgba(56,189,248,0.2); color: var(--cyan); }
  .hit {
    background: #0b1325; border: 1px solid #1e2d48; border-radius: 10px;
    padding: 10px 12px; margin-bottom: 9px;
  }
  .hit-top { display: flex; justify-content: space-between; font-size: 16px; font-weight: 700; margin-bottom: 5px; }
  .hit-title { font-size: 14px; color: #cbd5e1; margin-bottom: 6px; }
  .bar-bg { height: 7px; background: #1e293b; border-radius: 999px; overflow: hidden; }
  .bar-fill { height: 100%; border-radius: 999px; }
  .bar-bm25 { background: var(--amber); }
  .bar-vec { background: var(--purple); }
  .bar-rrf { background: var(--cyan); }
  .agentic-panel {
    display: none; grid-template-columns: 1fr 1.35fr; gap: 16px;
  }
  .agentic-panel.visible { display: grid; }
  .step-item {
    background: #0b1325; border-left: 4px solid var(--cyan); border-radius: 8px;
    padding: 10px 13px; margin-bottom: 9px;
  }
  .step-item.PASS { border-left-color: var(--green); }
  .step-item.REWRITE { border-left-color: var(--amber); }
  .step-item.PARTIAL { border-left-color: var(--red); }
  .step-head { display: flex; justify-content: space-between; font-weight: 800; font-size: 15px; margin-bottom: 4px; }
  .step-detail { font-size: 14px; color: #cbd5e1; }
  .answer-box {
    background: #081523; border: 1px solid #1e40af; border-radius: 10px;
    padding: 12px 14px; font-size: 14px; line-height: 1.5; color: #e2e8f0; margin-top: 10px;
  }
</style>
</head>
<body>
  <div class="header">
    <div class="brand">
      <h1>Hybrid &amp; <span>Agentic RAG</span> Studio</h1>
      <p>Emmanuel Corels Academy · Local BM25 + Dense Semantic Embeddings + RRF (k=60)</p>
    </div>
    <div class="stats">
      <div class="pill" id="docCount">14 Docs Indexed</div>
      <div class="pill">Zero External API Keys</div>
    </div>
  </div>

  <div class="controls">
    <div class="search-row">
      <input id="queryInput" type="text" value="ERR_POOL_4092" placeholder="Enter an exact error code, conceptual question, or multi-part query..." />
      <button class="btn" id="runBtn" onclick="runSearch()">Run Retrieval</button>
    </div>
    <div class="mode-row">
      <div class="modes">
        <button class="mode-btn" id="mode-bm25" onclick="setMode('bm25')">BM25 Only</button>
        <button class="mode-btn" id="mode-vector" onclick="setMode('vector')">Vector Only</button>
        <button class="mode-btn active" id="mode-hybrid" onclick="setMode('hybrid')">Hybrid RRF</button>
        <button class="mode-btn" id="mode-agentic" onclick="setMode('agentic')">Agentic RAG</button>
      </div>
      <div class="presets">
        <button class="preset-btn" id="preset-exact" onclick="loadPreset('ERR_POOL_4092', 'hybrid')">1. Exact Code: ERR_POOL_4092</button>
        <button class="preset-btn" id="preset-concept" onclick="loadPreset('how do we stop sluggish replies and avoid cold starts', 'hybrid')">2. Conceptual Paraphrase</button>
        <button class="preset-btn" id="preset-mixed" onclick="loadPreset('fix MCP-E-301 invalid parameters and prevent request throttling', 'hybrid')">3. Mixed Hybrid: MCP-E-301</button>
        <button class="preset-btn" id="preset-agentic" onclick="loadPreset('How do we fix ERR_POOL_4092 and what is our canary rollback threshold if the patch spikes 5xx errors?', 'agentic')">4. Agentic Multi-Part Loop</button>
      </div>
    </div>
  </div>

  <div class="grid-3">
    <div class="card" id="card-bm25">
      <h2>BM25 Lexical <span class="tag tag-bm25">k1=1.5 · b=0.75</span></h2>
      <div id="bm25List"></div>
    </div>
    <div class="card" id="card-vector">
      <h2>Dense Vector <span class="tag tag-vec">32-dim Cosine</span></h2>
      <div id="vectorList"></div>
    </div>
    <div class="card highlight" id="card-hybrid">
      <h2>Hybrid RRF Fusion <span class="tag tag-rrf">1/(60+r1)+1/(60+r2)</span></h2>
      <div id="hybridList"></div>
    </div>
  </div>

  <div class="agentic-panel" id="agenticPanel">
    <div class="card">
      <h2>Classic Single-Shot RAG <span class="tag" id="classicRecall" style="background:rgba(239,68,68,0.2);color:#f87171;">50% Recall</span></h2>
      <div id="classicSteps"></div>
      <div class="answer-box" id="classicAnswer"></div>
    </div>
    <div class="card highlight">
      <h2>Agentic RAG Self-Routing Loop <span class="tag" id="agenticRecall" style="background:rgba(34,197,94,0.2);color:#4ade80;">100% Recall</span></h2>
      <div id="agenticSteps"></div>
      <div class="answer-box" id="agenticAnswer"></div>
    </div>
  </div>

<script>
  let currentMode = 'hybrid';

  function setMode(m) {
    currentMode = m;
    ['bm25', 'vector', 'hybrid', 'agentic'].forEach(function(id) {
      document.getElementById('mode-' + id).classList.toggle('active', id === m);
    });
    ['bm25', 'vector', 'hybrid'].forEach(function(id) {
      document.getElementById('card-' + id).classList.toggle('highlight', id === m || (m === 'agentic' && id === 'hybrid'));
    });
    runSearch();
  }

  function loadPreset(q, m) {
    document.getElementById('queryInput').value = q;
    setMode(m);
  }

  function renderList(elId, items, scoreKey, maxVal, barCls, extraFn) {
    const el = document.getElementById(elId);
    if (!items || !items.length) {
      el.innerHTML = '<div class="hit"><div class="hit-top"><span>NO LEXICAL MATCH</span><span>0.0000</span></div><div class="hit-title">Zero exact query tokens found in corpus.</div></div>';
      return;
    }
    el.innerHTML = items.slice(0, 4).map(function(h) {
      const pct = Math.max(4, Math.min(100, (h[scoreKey] / maxVal) * 100));
      const scoreStr = Number(h[scoreKey]).toFixed(scoreKey === 'rrf_score' ? 6 : 4);
      const extra = extraFn ? (' · ' + extraFn(h)) : '';
      return '<div class="hit">'
        + '<div class="hit-top"><span>#' + h.rank + ' · ' + h.doc_id + '</span><span>' + scoreStr + '</span></div>'
        + '<div class="hit-title">' + h.title + extra + '</div>'
        + '<div class="bar-bg"><div class="bar-fill ' + barCls + '" style="width:' + pct + '%"></div></div>'
        + '</div>';
    }).join('');
  }

  function renderSteps(elId, steps) {
    document.getElementById(elId).innerHTML = steps.map(function(s) {
      return '<div class="step-item ' + s.status + '">'
        + '<div class="step-head"><span>' + s.step + '</span><span>' + s.status + '</span></div>'
        + '<div class="step-detail">' + s.detail + '</div>'
        + '</div>';
    }).join('');
  }

  async function runSearch() {
    const q = document.getElementById('queryInput').value.trim();
    if (!q) return;
    const res = await fetch('/api/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: q, mode: currentMode, top_k: 4 })
    });
    const data = await res.json();
    const maxB = data.bm25_hits.length ? Math.max.apply(null, data.bm25_hits.map(function(x){ return x.score; }).concat([1.0])) : 1.0;
    renderList('bm25List', data.bm25_hits, 'score', maxB, 'bar-bm25', function(h){ return 'terms: ' + h.matched_terms.slice(0, 3).join(', '); });
    renderList('vectorList', data.vector_hits, 'score', 1.0, 'bar-vec', function(h){ return h.top_concepts.slice(0, 2).join(', '); });
    renderList('hybridList', data.hybrid_hits, 'rrf_score', 0.033, 'bar-rrf', function(h){ return 'BM25 #' + (h.bm25_rank || '-') + ' · Vec #' + (h.vector_rank || '-'); });

    const ap = document.getElementById('agenticPanel');
    if (currentMode === 'agentic' && data.classic && data.agentic) {
      ap.classList.add('visible');
      document.getElementById('classicRecall').textContent = Math.round(data.classic.facet_recall * 100) + '% Recall (' + data.classic.retrieved_docs.join(', ') + ')';
      document.getElementById('agenticRecall').textContent = Math.round(data.agentic.facet_recall * 100) + '% Recall (' + data.agentic.retrieved_docs.join(', ') + ') · ' + data.agentic.latency_ms + ' ms';
      renderSteps('classicSteps', data.classic.steps);
      renderSteps('agenticSteps', data.agentic.steps);
      document.getElementById('classicAnswer').textContent = data.classic.answer;
      document.getElementById('agenticAnswer').textContent = data.agentic.answer;
    } else {
      ap.classList.remove('visible');
    }
  }

  runSearch();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML_PAGE
