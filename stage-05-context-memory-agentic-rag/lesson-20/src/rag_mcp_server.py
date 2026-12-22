"""Reusable FastMCP Server exposing the Self-Correcting Agentic RAG Engine over STDIO."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.fastmcp import FastMCP

from src.citation_verifier import CitationVerifier
from src.knowledge_base import HybridKnowledgeBase
from src.self_correcting_rag import SelfCorrectingRAGEngine

mcp = FastMCP("eca-self-correcting-rag")
kb = HybridKnowledgeBase()
verifier = CitationVerifier()
engine = SelfCorrectingRAGEngine(kb=kb, verifier=verifier)


@mcp.tool()
def ask_verified_rag(query: str, max_retries: int = 2) -> dict[str, Any]:
    """Answer a question using Self-Correcting Agentic RAG with 100% verified inline citations or safe abstention."""
    return engine.ask(query=query, max_retries=max_retries)


@mcp.tool()
def search_knowledge_base(query: str, top_k: int = 5) -> dict[str, Any]:
    """Run local Hybrid Search (Okapi BM25 + 32-dim Semantic Vectors + RRF k=60) over the indexed corpus."""
    hits = kb.hybrid_search(query=query, top_k=top_k)
    return {
        "query": query,
        "top_k": top_k,
        "hit_count": len(hits),
        "results": hits,
    }


@mcp.tool()
def verify_answer_citations(answer_text: str, cited_chunks: list[str]) -> dict[str, Any]:
    """Audit every atomic claim in an answer against a list of chunk IDs (e.g. 'DOC-03#S1.1') or citation tags."""
    pool = {}
    for ref in cited_chunks:
        if ref in kb.chunk_map:
            c = kb.chunk_map[ref]
            pool[c.citation_tag] = c
        elif ref in kb.tag_map:
            pool[ref] = kb.tag_map[ref]
    report = verifier.verify(answer_text=answer_text, retrieved_chunks=pool)
    return report.to_dict()


@mcp.resource("rag://corpus/index")
def corpus_index() -> str:
    """Return a JSON index of all indexed engineering runbooks and chunk counts."""
    docs = kb.list_documents()
    return json.dumps({
        "document_count": len(docs),
        "total_chunks": len(kb.chunks),
        "documents": docs,
    }, indent=2)


@mcp.resource("rag://doc/{doc_id}")
def get_corpus_document(doc_id: str) -> str:
    """Return the exact line-numbered markdown content for a specific document ID (e.g. DOC-03)."""
    doc = kb.get_document(doc_id)
    if not doc:
        return json.dumps({"error": f"Document {doc_id} not found."})
    return doc["numbered_content"]


if __name__ == "__main__":
    mcp.run(transport="stdio")
