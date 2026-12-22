"""Unit & API tests for Lesson 19 Hybrid Search & Agentic RAG Engine."""

from fastapi.testclient import TestClient

from src.corpus import load_corpus
from src.hybrid_rag import AgenticRAGEngine, HybridRRFEngine
from ui.rag_studio import app


def test_corpus_loads_all_14_documents_with_metadata():
    docs = load_corpus()
    assert len(docs) == 14
    doc_ids = {d.doc_id for d in docs}
    assert "DOC-01" in doc_ids
    assert "DOC-14" in doc_ids
    assert all(d.title and d.category and d.content for d in docs)


def test_bm25_wins_exact_error_codes():
    engine = HybridRRFEngine()
    pool_hits = engine.search_bm25("ERR_POOL_4092", top_k=3)
    assert pool_hits[0].doc_id == "DOC-01"
    assert "err_pool_4092" in pool_hits[0].matched_terms

    mcp_hits = engine.search_bm25("MCP-E-301", top_k=3)
    assert mcp_hits[0].doc_id == "DOC-02"
    assert "mcp-e-301" in mcp_hits[0].matched_terms


def test_vector_wins_conceptual_paraphrase():
    engine = HybridRRFEngine()
    query = "how do we stop sluggish replies and avoid cold starts"
    vec_hits = engine.search_vector(query, top_k=3)
    assert vec_hits[0].doc_id == "DOC-07"
    assert vec_hits[0].score > 0.5


def test_hybrid_rrf_formula_and_mixed_query_win():
    engine = HybridRRFEngine(rrf_k=60)
    query = "fix MCP-E-301 invalid parameters and prevent request throttling"
    hits = engine.search_hybrid_rrf(query, top_k=3)
    top = hits[0]
    assert top.doc_id == "DOC-02"
    expected_rrf = (1.0 / (60 + top.bm25_rank)) + (1.0 / (60 + top.vector_rank))
    assert abs(top.rrf_score - round(expected_rrf, 6)) < 1e-6


def test_agentic_rag_outperforms_classic_single_shot_rag():
    engine = AgenticRAGEngine()
    query = "How do we fix ERR_POOL_4092 and what is our canary rollback threshold if the patch spikes 5xx errors?"
    classic = engine.run_classic_rag(query, top_k=2)
    agentic = engine.run_agentic_rag(query, top_k=2)

    assert classic.facet_recall < 1.0
    assert agentic.facet_recall == 1.0
    assert "DOC-01" in agentic.retrieved_docs
    assert "DOC-06" in agentic.retrieved_docs
    assert any("Rewrite" in s.step for s in agentic.steps)


def test_rag_studio_fastapi_endpoints():
    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["docs_indexed"] == 14

    corpus = client.get("/api/corpus")
    assert corpus.status_code == 200
    assert corpus.json()["count"] == 14

    resp = client.post(
        "/api/search",
        json={
            "query": "How do we fix ERR_POOL_4092 and what is our canary rollback threshold if the patch spikes 5xx errors?",
            "mode": "agentic",
            "top_k": 4,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["agentic"]["facet_recall"] == 1.0
    assert len(data["hybrid_hits"]) == 4
