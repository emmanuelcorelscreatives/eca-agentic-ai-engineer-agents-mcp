"""Interactive Agent Memory Studio Web UI (FastAPI on http://127.0.0.1:8018)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from src.memory_agent import PersistentMemoryAgent
from src.memory_demo import DEFAULT_DB, RESTART_TIME, run_full_demo
from src.memory_store import MemoryStore

app = FastAPI(title="Agent Memory Studio — Persistent Agent Memory")
DB_PATH = DEFAULT_DB


def get_store() -> MemoryStore:
    if not DB_PATH.exists():
        run_full_demo(DB_PATH)
    return MemoryStore(DB_PATH)


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    user_id: str = "maya_dev"
    top_k: int = 4


class WriteMemoryRequest(BaseModel):
    user_id: str = "maya_dev"
    memory_key: str = Field(..., min_length=1)
    memory_type: str = Field("fact", pattern="^(fact|preference|episode|policy)$")
    content: str = Field(..., min_length=2)
    importance: float = Field(0.85, ge=0.1, le=1.0)
    confidence: float = Field(0.95, ge=0.1, le=1.0)


class ForgetRequest(BaseModel):
    memory_id: str = Field(..., min_length=1)
    reason: str = "forgotten_in_studio"


@app.get("/api/stats")
def api_stats(user_id: str = "maya_dev") -> dict[str, Any]:
    store = get_store()
    stats = store.get_stats(user_id=user_id)
    sessions = store.list_sessions(user_id=user_id)
    memories = [m.__dict__ for m in store.get_active_memories(user_id, now=RESTART_TIME)]
    audit = store.get_audit_log(user_id=user_id, limit=12)
    session_details = [
        {**s, "turns": store.get_session_turns(s["session_id"], limit=10)}
        for s in sessions
    ]
    return {
        "user_id": user_id,
        "db_file": DB_PATH.name,
        "stats": stats,
        "sessions": session_details,
        "memories": memories,
        "audit": audit,
    }


@app.post("/api/search")
def api_search(req: SearchRequest) -> dict[str, Any]:
    store = get_store()
    agent = PersistentMemoryAgent(store, user_id=req.user_id)
    hits, latency_ms = agent.recall(req.query, top_k=req.top_k, now=RESTART_TIME)
    return {
        "query": req.query,
        "user_id": req.user_id,
        "latency_ms": latency_ms,
        "count": len(hits),
        "hits": [
            {
                "memory_id": h.memory.memory_id,
                "memory_key": h.memory.memory_key,
                "memory_type": h.memory.memory_type,
                "content": h.memory.content,
                "access_count": h.memory.access_count + 1,
                "semantic_score": h.semantic_score,
                "importance_score": h.importance_score,
                "recency_score": h.recency_score,
                "hybrid_score": h.hybrid_score,
            }
            for h in hits
        ],
    }


@app.post("/api/memories")
def api_write_memory(req: WriteMemoryRequest) -> dict[str, Any]:
    store = get_store()
    res = store.upsert_memory(
        user_id=req.user_id,
        memory_key=req.memory_key.strip(),
        memory_type=req.memory_type,
        content=req.content.strip(),
        importance=req.importance,
        confidence=req.confidence,
        now=RESTART_TIME,
    )
    return {"ok": True, **res}


@app.post("/api/forget")
def api_forget(req: ForgetRequest) -> dict[str, Any]:
    store = get_store()
    ok = store.forget_memory(req.memory_id, reason=req.reason, now=RESTART_TIME)
    if not ok:
        raise HTTPException(status_code=404, detail="Active memory_id not found")
    return {"ok": True, "memory_id": req.memory_id}


@app.post("/api/reset")
def api_reset() -> dict[str, Any]:
    run_full_demo(DB_PATH)
    return {"ok": True}


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Agent Memory Studio — Persistent Agent Memory</title>
<style>
  :root {
    --bg: #070D1A; --panel: #0F172A; --card: #131E35; --border: #1E293B;
    --text: #E2E8F0; --muted: #94A3B8; --cyan: #38BDF8; --green: #34D399;
    --amber: #FBBF24; --purple: #A78BFA; --red: #F87171;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at top right, #0F203D 0%, var(--bg) 55%);
    color: var(--text);
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    padding: 28px 34px; font-size: 16px;
  }
  .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 22px; padding-bottom: 16px; border-bottom: 1px solid var(--border); }
  .title-wrap h1 { font-size: 28px; font-weight: 800; letter-spacing: -0.02em; }
  .title-wrap h1 span { color: var(--cyan); }
  .title-wrap p { color: var(--muted); font-size: 14px; margin-top: 4px; }
  .user-pill { background: rgba(56, 189, 248, 0.12); border: 1px solid rgba(56, 189, 248, 0.35); color: var(--cyan); padding: 8px 16px; border-radius: 999px; font-weight: 600; font-size: 14px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 22px; }
  .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 16px 20px; }
  .kpi .label { color: var(--muted); font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; }
  .kpi .val { font-size: 32px; font-weight: 800; margin-top: 6px; color: #F8FAFC; }
  .kpi .sub { color: var(--cyan); font-size: 13px; margin-top: 4px; }
  .main-grid { display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 22px; }
  .panel { background: var(--panel); border: 1px solid var(--border); border-radius: 16px; padding: 20px; }
  .panel h2 { font-size: 18px; font-weight: 700; margin-bottom: 14px; display: flex; align-items: center; justify-content: space-between; }
  .search-bar { display: flex; gap: 10px; margin-bottom: 12px; }
  input, select, textarea { background: #0B1220; border: 1px solid #29384D; color: #F8FAFC; border-radius: 10px; padding: 11px 14px; font-size: 15px; outline: none; }
  input:focus, select:focus, textarea:focus { border-color: var(--cyan); }
  .search-bar input { flex: 1; }
  button { background: linear-gradient(135deg, #0284C7, #38BDF8); color: #04101D; border: none; border-radius: 10px; padding: 11px 18px; font-weight: 700; font-size: 14px; cursor: pointer; }
  button.danger { background: rgba(248, 113, 113, 0.15); color: var(--red); border: 1px solid rgba(248, 113, 113, 0.4); padding: 6px 12px; font-size: 13px; }
  .quick-pills { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
  .pill { background: #13203A; border: 1px solid #233658; color: #CBD5E1; padding: 6px 12px; border-radius: 999px; font-size: 13px; cursor: pointer; }
  .pill:hover { border-color: var(--cyan); color: var(--cyan); }
  .hit-card, .mem-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; margin-bottom: 12px; }
  .card-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .key-name { font-family: "Cascadia Code", monospace; font-size: 15px; font-weight: 700; color: #F8FAFC; }
  .badge { padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; text-transform: uppercase; }
  .badge.fact { background: rgba(56, 189, 248, 0.16); color: var(--cyan); }
  .badge.preference { background: rgba(167, 139, 250, 0.18); color: var(--purple); }
  .badge.episode { background: rgba(251, 191, 36, 0.16); color: var(--amber); }
  .badge.policy { background: rgba(52, 211, 153, 0.16); color: var(--green); }
  .content-text { color: #CBD5E1; font-size: 14px; line-height: 1.45; margin-bottom: 10px; }
  .bars { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  .bar-item { font-size: 12px; color: var(--muted); }
  .bar-track { height: 7px; background: #0B1220; border-radius: 999px; margin-top: 4px; overflow: hidden; }
  .bar-fill { height: 100%; border-radius: 999px; }
  .tabs { display: flex; gap: 8px; margin-bottom: 14px; }
  .tab { background: #0B1220; border: 1px solid var(--border); color: var(--muted); padding: 8px 14px; border-radius: 10px; cursor: pointer; font-weight: 600; font-size: 14px; }
  .tab.active { background: rgba(56, 189, 248, 0.14); border-color: var(--cyan); color: var(--cyan); }
  .form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 10px; }
  .audit-row { display: flex; justify-content: space-between; font-size: 13px; padding: 8px 10px; background: #0B1220; border-radius: 8px; margin-bottom: 6px; border-left: 3px solid var(--cyan); }
  .turn-box { background: #0B1220; border-radius: 8px; padding: 10px 12px; margin-top: 8px; font-size: 13px; }
  .turn-role { color: var(--cyan); font-weight: 700; text-transform: uppercase; font-size: 11px; }
  .status-banner { display: none; background: rgba(52, 211, 153, 0.15); border: 1px solid rgba(52, 211, 153, 0.4); color: var(--green); padding: 10px 14px; border-radius: 10px; margin-bottom: 12px; font-size: 14px; font-weight: 600; }
</style>
</head>
<body>
  <div class="header">
    <div class="title-wrap">
      <h1>Agent <span>Memory Studio</span></h1>
      <p>3-Tier Persistent Memory · Short-Term SQLite Sessions + Long-Term Typed Memory + Local Semantic Recall</p>
    </div>
    <div class="user-pill">Active User: maya_dev · SQLite: agent_memory.db</div>
  </div>
  <div class="kpi-grid">
    <div class="kpi"><div class="label">Short-Term Sessions</div><div class="val" id="kpi-sessions">-</div><div class="sub" id="kpi-turns">0 persisted turns</div></div>
    <div class="kpi"><div class="label">Active Long-Term Memories</div><div class="val" id="kpi-active">-</div><div class="sub" id="kpi-types">fact / pref / episode / policy</div></div>
    <div class="kpi"><div class="label">Superseded / Forgotten / Expired</div><div class="val" id="kpi-lifecycle">-</div><div class="sub" id="kpi-audit">0 audit trail events</div></div>
    <div class="kpi"><div class="label">Last Semantic Recall Latency</div><div class="val" id="kpi-latency">0.00 ms</div><div class="sub">0.60 Sem + 0.25 Imp + 0.15 Rec</div></div>
  </div>
  <div class="main-grid">
    <div class="panel">
      <h2><span>Semantic + Hybrid Recall Playground</span><span style="font-size:13px; color:var(--muted)" id="search-meta">Ready</span></h2>
      <div class="search-bar">
        <input id="search-input" type="text" value="database stack and deployment target for billing" placeholder="Ask a semantic memory query..." />
        <button id="search-btn" onclick="runSearch()">Recall</button>
      </div>
      <div class="quick-pills">
        <span class="pill" id="pill-db" onclick="quickSearch('database stack and deployment target for billing')">Database &amp; Deployment</span>
        <span class="pill" id="pill-outage" onclick="quickSearch('production outage connection pool incident')">Outage Postmortem</span>
        <span class="pill" id="pill-style" onclick="quickSearch('how should answers be formatted concise style')">Response Style</span>
        <span class="pill" id="pill-policy" onclick="quickSearch('destructive SQL production guardrail policy')">Safety Policy</span>
      </div>
      <div id="search-results"></div>
    </div>
    <div class="panel">
      <div class="tabs">
        <div class="tab active" id="tab-btn-memories" onclick="switchTab('memories')">Long-Term Memories</div>
        <div class="tab" id="tab-btn-sessions" onclick="switchTab('sessions')">Short-Term Sessions</div>
        <div class="tab" id="tab-btn-write" onclick="switchTab('write')">Write / Supersede</div>
      </div>
      <div id="status-banner" class="status-banner"></div>
      <div id="tab-memories"></div>
      <div id="tab-sessions" style="display:none"></div>
      <div id="tab-write" style="display:none">
        <div class="form-grid">
          <input id="w-key" type="text" value="deploy_target" placeholder="memory_key (e.g. deploy_target)" />
          <select id="w-type">
            <option value="fact">fact</option>
            <option value="preference">preference</option>
            <option value="episode">episode</option>
            <option value="policy">policy</option>
          </select>
        </div>
        <textarea id="w-content" rows="3" style="width:100%; margin-bottom:10px">Production workloads deploy to Kubernetes cluster eu-west-2 with ArgoCD GitOps.</textarea>
        <div class="form-grid">
          <input id="w-imp" type="number" step="0.05" min="0.1" max="1.0" value="0.92" />
          <button id="write-submit-btn" onclick="writeMemory()">Upsert Memory into SQLite</button>
        </div>
        <h2 style="margin-top:18px; font-size:15px;">Live SQLite Audit Trail</h2>
        <div id="audit-list"></div>
      </div>
    </div>
  </div>
<script>
let currentTab = 'memories';
function switchTab(name) {
  currentTab = name;
  ['memories', 'sessions', 'write'].forEach(function(t) {
    document.getElementById('tab-' + t).style.display = t === name ? 'block' : 'none';
    document.getElementById('tab-btn-' + t).classList.toggle('active', t === name);
  });
}
function showBanner(msg) {
  var el = document.getElementById('status-banner');
  el.textContent = msg;
  el.style.display = 'block';
  setTimeout(function() { el.style.display = 'none'; }, 5000);
}
async function loadState() {
  var res = await fetch('/api/stats?user_id=maya_dev');
  var data = await res.json();
  var s = data.stats;
  document.getElementById('kpi-sessions').textContent = s.sessions;
  document.getElementById('kpi-turns').textContent = s.turns + ' persisted turns';
  document.getElementById('kpi-active').textContent = s.active_memories;
  var typeSummary = Object.entries(s.by_type).map(function(kv) { return kv[1] + ' ' + kv[0]; }).join(' · ');
  document.getElementById('kpi-types').textContent = typeSummary || 'none';
  document.getElementById('kpi-lifecycle').textContent = s.superseded_memories + ' / ' + s.forgotten_memories + ' / ' + s.expired_memories;
  document.getElementById('kpi-audit').textContent = s.audit_events + ' audit trail events';
  document.getElementById('tab-memories').innerHTML = data.memories.map(function(m) {
    return '<div class="mem-card">' +
      '<div class="card-top"><div><span class="key-name">' + m.memory_key + '</span>' +
      '<span class="badge ' + m.memory_type + '" style="margin-left:8px">' + m.memory_type + '</span></div>' +
      '<button class="danger" data-id="' + m.memory_id + '" data-key="' + m.memory_key + '" onclick="forgetBtn(this)">Forget</button></div>' +
      '<div class="content-text">' + m.content + '</div>' +
      '<div style="font-size:12px; color:var(--muted)">ID: ' + m.memory_id + ' · Importance: ' + m.importance.toFixed(2) + ' · Confidence: ' + m.confidence.toFixed(2) + ' · Accesses: ' + m.access_count + '</div></div>';
  }).join('');
  document.getElementById('tab-sessions').innerHTML = data.sessions.map(function(sess) {
    var turnsHtml = sess.turns.map(function(t) {
      return '<div class="turn-box"><div class="turn-role">' + t.role + ' (' + t.token_estimate + ' est. tokens)</div><div style="margin-top:3px; color:#CBD5E1">' + t.content + '</div></div>';
    }).join('');
    return '<div class="mem-card"><div class="card-top"><span class="key-name">' + sess.session_id + ' — ' + sess.title + '</span><span class="badge fact">' + sess.turn_count + ' turns</span></div>' + turnsHtml + '</div>';
  }).join('');
  document.getElementById('audit-list').innerHTML = data.audit.slice(0, 6).map(function(a) {
    return '<div class="audit-row"><span><strong>[' + a.action + ']</strong> ' + a.memory_key + '</span><span style="color:var(--muted)">' + a.memory_id + '</span></div>';
  }).join('');
}
function forgetBtn(btn) {
  forgetMemory(btn.getAttribute('data-id'), btn.getAttribute('data-key'));
}
function quickSearch(q) { document.getElementById('search-input').value = q; runSearch(); }
async function runSearch() {
  var query = document.getElementById('search-input').value.trim();
  if (!query) return;
  var res = await fetch('/api/search', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ query: query, user_id: 'maya_dev', top_k: 4 })
  });
  var data = await res.json();
  document.getElementById('kpi-latency').textContent = data.latency_ms.toFixed(2) + ' ms';
  document.getElementById('search-meta').textContent = data.count + ' matches · ' + data.latency_ms.toFixed(2) + ' ms';
  if (data.hits.length === 0) {
    document.getElementById('search-results').innerHTML = '<div class="hit-card">No active memories crossed the 0.08 semantic threshold.</div>';
  } else {
    document.getElementById('search-results').innerHTML = data.hits.map(function(h) {
      var sW = Math.min(100, h.semantic_score * 100);
      var iW = Math.min(100, h.importance_score * 100);
      var rW = Math.min(100, h.recency_score * 100);
      var hW = Math.min(100, h.hybrid_score * 100);
      return '<div class="hit-card"><div class="card-top"><div><span class="key-name">' + h.memory_key + '</span>' +
        '<span class="badge ' + h.memory_type + '" style="margin-left:8px">' + h.memory_type + '</span></div>' +
        '<span style="font-weight:800; color:var(--green); font-size:15px">Hybrid ' + h.hybrid_score.toFixed(4) + '</span></div>' +
        '<div class="content-text">' + h.content + '</div><div class="bars">' +
        '<div class="bar-item">Semantic ' + h.semantic_score.toFixed(3) + '<div class="bar-track"><div class="bar-fill" style="width:' + sW + '%; background:var(--cyan)"></div></div></div>' +
        '<div class="bar-item">Importance ' + h.importance_score.toFixed(3) + '<div class="bar-track"><div class="bar-fill" style="width:' + iW + '%; background:var(--purple)"></div></div></div>' +
        '<div class="bar-item">Recency ' + h.recency_score.toFixed(3) + '<div class="bar-track"><div class="bar-fill" style="width:' + rW + '%; background:var(--amber)"></div></div></div>' +
        '<div class="bar-item">Hybrid ' + h.hybrid_score.toFixed(3) + '<div class="bar-track"><div class="bar-fill" style="width:' + hW + '%; background:var(--green)"></div></div></div>' +
        '</div></div>';
    }).join('');
  }
  await loadState();
}
async function writeMemory() {
  var payload = {
    user_id: 'maya_dev',
    memory_key: document.getElementById('w-key').value,
    memory_type: document.getElementById('w-type').value,
    content: document.getElementById('w-content').value,
    importance: parseFloat(document.getElementById('w-imp').value || '0.85')
  };
  var res = await fetch('/api/memories', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload)
  });
  var data = await res.json();
  showBanner('SQLite ' + data.action + ': ' + payload.memory_key + ' (' + data.memory_id + ')');
  await loadState();
  await runSearch();
}
async function forgetMemory(id, key) {
  await fetch('/api/forget', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ memory_id: id, reason: 'studio_forget_click' })
  });
  showBanner('Forgotten memory: ' + key + ' (' + id + ') — excluded from future recall.');
  await loadState();
  await runSearch();
}
loadState().then(runSearch);
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML_PAGE
