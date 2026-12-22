"""CLI runner comparing BM25, Vector, Hybrid RRF, Classic RAG, and Agentic RAG."""

from __future__ import annotations

import argparse

from src.hybrid_rag import AgenticRAGEngine, HybridRRFEngine

BENCHMARKS: tuple[tuple[str, str], ...] = (
    ("EXACT ERROR CODE", "ERR_POOL_4092"),
    ("CONCEPTUAL PARAPHRASE", "how do we stop sluggish replies and avoid cold starts"),
    ("MIXED HYBRID QUERY", "fix MCP-E-301 invalid parameters and prevent request throttling"),
)

COMPOUND_QUERY = (
    "How do we fix ERR_POOL_4092 and what is our canary rollback threshold if the patch spikes 5xx errors?"
)


def run_compare() -> None:
    hybrid = HybridRRFEngine()
    agentic = AgenticRAGEngine(hybrid)

    print(f"=== Loaded {len(hybrid.documents)} Engineering Docs (BM25 k1=1.5 b=0.75 | 32-dim Vectors | RRF k=60) ===\n")

    for label, query in BENCHMARKS:
        b_hits = hybrid.search_bm25(query, top_k=3)
        v_hits = hybrid.search_vector(query, top_k=3)
        h_hits = hybrid.search_hybrid_rrf(query, top_k=3)

        b_top = f"{b_hits[0].doc_id} (score={b_hits[0].score:.4f})" if b_hits else "NO HIT (0.0000)"
        v_top = f"{v_hits[0].doc_id} (cos={v_hits[0].score:.4f})" if v_hits else "NO HIT (0.0000)"
        h_top = (
            f"{h_hits[0].doc_id} (rrf={h_hits[0].rrf_score:.6f}, "
            f"bm25=#{h_hits[0].bm25_rank}, vec=#{h_hits[0].vector_rank})"
        )
        print(f"[{label}] Query: \"{query}\"")
        print(f"  BM25 Only   -> #1 {b_top}")
        print(f"  Vector Only -> #1 {v_top}")
        print(f"  Hybrid RRF  -> #1 {h_top} — {h_hits[0].title}\n")

    print("=== Classic Single-Shot RAG vs. Agentic RAG Loop ===")
    print(f"Query: \"{COMPOUND_QUERY}\"\n")

    classic = agentic.run_classic_rag(COMPOUND_QUERY, top_k=2)
    print(f"[CLASSIC RAG] Docs: {list(classic.retrieved_docs)} | Facet Recall: {int(classic.facet_recall * 100)}% ({len(classic.facets_covered)}/{len(classic.facets_expected)})")
    for s in classic.steps:
        print(f"  - {s.step} [{s.status}]: {s.detail}")

    print()
    ag = agentic.run_agentic_rag(COMPOUND_QUERY, top_k=2)
    print(f"[AGENTIC RAG] Docs: {list(ag.retrieved_docs)} | Facet Recall: {int(ag.facet_recall * 100)}% ({len(ag.facets_covered)}/{len(ag.facets_expected)})")
    for s in ag.steps:
        print(f"  - {s.step} [{s.status}]: {s.detail}")


def run_agentic_cli(query: str) -> None:
    agentic = AgenticRAGEngine()
    res = agentic.run_agentic_rag(query, top_k=2)
    print(f"=== Agentic RAG Trace ===")
    print(f"Query: {res.query}")
    print(f"Retrieved Docs: {list(res.retrieved_docs)} | Facet Recall: {int(res.facet_recall * 100)}% | Latency: {res.latency_ms:.2f} ms\n")
    for s in res.steps:
        print(f"  [{s.status:7}] {s.step}: {s.detail}")
    print(f"\nGrounded Answer:\n  {res.answer}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Hybrid Search & Agentic RAG CLI")
    parser.add_argument("--compare", action="store_true", help="Run BM25 vs Vector vs Hybrid RRF and Classic vs Agentic RAG benchmark")
    parser.add_argument("--agentic", type=str, help="Run the full Agentic RAG loop on a custom query")
    args = parser.parse_args()

    if args.agentic:
        run_agentic_cli(args.agentic)
    else:
        run_compare()


if __name__ == "__main__":
    main()
