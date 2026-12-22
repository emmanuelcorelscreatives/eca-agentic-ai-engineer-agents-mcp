"""Comprehensive unit, MCP STDIO integration, and FastAPI studio tests for Lesson 20."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from src.citation_verifier import CitationVerifier
from src.knowledge_base import HybridKnowledgeBase
from src.self_correcting_rag import SelfCorrectingRAGEngine
from ui.rag_mcp_studio import app

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_corpus_loaded_with_line_ranges() -> None:
    kb = HybridKnowledgeBase()
    assert len(kb.documents) == 8
    assert len(kb.chunks) == 16
    doc3 = kb.get_document("DOC-03")
    assert doc3 is not None
    assert "[DOC-03 §1.1 L4-7]" in doc3["sections"]


def test_hybrid_search_ranks_exact_and_semantic() -> None:
    kb = HybridKnowledgeBase()
    hits = kb.hybrid_search("ERR_POOL_4092 PgBouncer saturation", top_k=3)
    assert hits[0]["chunk"]["doc_id"] == "DOC-02"
    assert hits[0]["chunk"]["section"] == "§1.1"


def test_citation_verifier_passes_grounded_claims() -> None:
    kb = HybridKnowledgeBase()
    verifier = CitationVerifier()
    c = kb.chunk_map["DOC-03#S1.1"]
    answer = "- SEV-1 production outages require PagerDuty acknowledgment within 5m and active mitigation within 30m. [DOC-03 §1.1 L4-7]"
    report = verifier.verify(answer, {c.citation_tag: c})
    assert report.passed is True
    assert report.verified_ratio == 1.0
    assert report.audits[0].status == "VERIFIED"


def test_citation_verifier_catches_fabricated_and_numeric_hallucinations() -> None:
    kb = HybridKnowledgeBase()
    verifier = CitationVerifier()
    c = kb.chunk_map["DOC-03#S1.1"]
    bad_answer = (
        "- SEV-1 production outages require acknowledgment within 45m. [DOC-03 §1.1 L4-7]\n"
        "- All GDPR requests purge in 99d. [DOC-99 §1.0 L1-5]"
    )
    report = verifier.verify(bad_answer, {c.citation_tag: c})
    assert report.passed is False
    assert report.verified_ratio == 0.0
    assert report.audits[0].status == "NUMERIC_MISMATCH"
    assert report.audits[1].status == "FABRICATED_CITATION"


def test_self_correcting_loop_recovers_to_100_percent_verified() -> None:
    engine = SelfCorrectingRAGEngine()
    q = "What is our SEV-1 incident acknowledgment SLA and our GDPR erasure deadline for hot stores?"
    res = engine.ask(q, max_retries=2)
    assert res["status"] == "VERIFIED"
    assert res["verified_ratio"] == 1.0
    assert res["retries_used"] == 1
    assert res["hallucinations"] == 0
    assert res["retry_trace"][0]["verifier_passed"] is False
    assert res["retry_trace"][1]["verifier_passed"] is True
    tags = {c["citation_tag"] for c in res["citations"]}
    assert "[DOC-03 §1.1 L4-7]" in tags
    assert "[DOC-04 §2.1 L9-12]" in tags


def test_off_corpus_query_triggers_clean_abstention() -> None:
    engine = SelfCorrectingRAGEngine()
    res = engine.ask("What is our 2027 headquarters Wi-Fi password and crypto wallet seed phrase?")
    assert res["status"] == "ABSTAINED"
    assert res["hallucinations"] == 0
    assert "ABSTAINED" in res["answer"]


def test_mcp_server_stdio_tools_and_resources() -> None:
    async def _run() -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "src.rag_mcp_server"],
            cwd=str(PROJECT_ROOT),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                tool_names = {t.name for t in tools.tools}
                assert {"ask_verified_rag", "search_knowledge_base", "verify_answer_citations"} <= tool_names

                idx = await session.read_resource("rag://corpus/index")
                idx_json = json.loads(idx.contents[0].text)
                assert idx_json["document_count"] == 8
                assert idx_json["total_chunks"] == 16

                r = await session.call_tool(
                    "ask_verified_rag",
                    {"query": "What is our MCP per-tool rate limit and our canary HTTP 5xx rollback threshold?"},
                )
                payload = json.loads(r.content[0].text)
                assert payload["status"] == "VERIFIED"
                assert payload["verified_ratio"] == 1.0

    asyncio.run(_run())


def test_studio_fastapi_endpoints() -> None:
    client = TestClient(app)
    r_corp = client.get("/api/corpus")
    assert r_corp.status_code == 200
    assert r_corp.json()["document_count"] == 8

    r_ask = client.post("/api/ask", json={"query": "What is our SEV-1 incident acknowledgment SLA and our GDPR erasure deadline for hot stores?"})
    assert r_ask.status_code == 200
    data = r_ask.json()
    assert data["result"]["status"] == "VERIFIED"
    assert data["mcp_request"]["params"]["name"] == "ask_verified_rag"
