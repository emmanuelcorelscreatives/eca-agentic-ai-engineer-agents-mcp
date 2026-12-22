"""Reciprocal Rank Fusion (RRF) Hybrid Search + Classic vs. Agentic RAG Engine."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, asdict

from src.bm25_index import BM25Index, SearchHit
from src.corpus import Document, load_corpus
from src.vector_index import LocalVectorIndex, VectorHit

CODE_PATTERN = re.compile(r"\b[A-Z]{2,5}[-_][A-Z0-9]{1,5}[-_][0-9]{2,5}\b")


@dataclass(frozen=True)
class HybridHit:
    doc_id: str
    title: str
    category: str
    rrf_score: float
    rank: int
    bm25_rank: int | None
    bm25_score: float
    vector_rank: int | None
    vector_score: float
    snippet: str


@dataclass(frozen=True)
class AgenticStep:
    step: str
    status: str
    detail: str
    doc_ids: tuple[str, ...]


@dataclass(frozen=True)
class RAGResult:
    mode: str
    query: str
    retrieved_docs: tuple[str, ...]
    facets_expected: tuple[str, ...]
    facets_covered: tuple[str, ...]
    facet_recall: float
    answer: str
    steps: tuple[AgenticStep, ...]
    latency_ms: float

    def to_dict(self) -> dict:
        return asdict(self)


class HybridRRFEngine:
    """Combines BM25 lexical ranking and LocalVectorIndex semantic ranking via RRF."""

    def __init__(self, documents: list[Document] | None = None, rrf_k: int = 60) -> None:
        self.documents = documents if documents is not None else load_corpus()
        self.doc_by_id = {d.doc_id: d for d in self.documents}
        self.bm25 = BM25Index(self.documents, k1=1.5, b=0.75)
        self.vector = LocalVectorIndex(self.documents)
        self.rrf_k = rrf_k

    def search_bm25(self, query: str, top_k: int = 5) -> list[SearchHit]:
        return self.bm25.search(query, top_k=top_k)

    def search_vector(self, query: str, top_k: int = 5) -> list[VectorHit]:
        return self.vector.search(query, top_k=top_k)

    def search_hybrid_rrf(self, query: str, top_k: int = 5) -> list[HybridHit]:
        pool_k = len(self.documents)
        bm25_hits = self.bm25.search(query, top_k=pool_k)
        vec_hits = self.vector.search(query, top_k=pool_k)

        bm25_map = {h.doc_id: h for h in bm25_hits}
        vec_map = {h.doc_id: h for h in vec_hits}
        candidate_ids = set(bm25_map) | set(vec_map)

        fused: list[tuple[float, str]] = []
        for doc_id in candidate_ids:
            score = 0.0
            if doc_id in bm25_map:
                score += 1.0 / (self.rrf_k + bm25_map[doc_id].rank)
            if doc_id in vec_map:
                score += 1.0 / (self.rrf_k + vec_map[doc_id].rank)
            fused.append((score, doc_id))

        fused.sort(key=lambda item: (-item[0], item[1]))
        results: list[HybridHit] = []
        for rank, (rrf_score, doc_id) in enumerate(fused[:top_k], start=1):
            doc = self.doc_by_id[doc_id]
            b_hit = bm25_map.get(doc_id)
            v_hit = vec_map.get(doc_id)
            results.append(
                HybridHit(
                    doc_id=doc.doc_id,
                    title=doc.title,
                    category=doc.category,
                    rrf_score=round(rrf_score, 6),
                    rank=rank,
                    bm25_rank=b_hit.rank if b_hit else None,
                    bm25_score=b_hit.score if b_hit else 0.0,
                    vector_rank=v_hit.rank if v_hit else None,
                    vector_score=v_hit.score if v_hit else 0.0,
                    snippet=doc.content.splitlines()[0][:140],
                )
            )
        return results


class AgenticRAGEngine:
    """Compares brittle Classic single-shot RAG against a self-routing Agentic RAG loop."""

    def __init__(self, hybrid: HybridRRFEngine | None = None) -> None:
        self.hybrid = hybrid or HybridRRFEngine()

    def _extract_facets(self, query: str) -> list[tuple[str, str]]:
        """Identify distinct sub-questions / exact error codes in a user query."""
        facets: list[tuple[str, str]] = []
        codes = CODE_PATTERN.findall(query)
        for code in codes:
            facets.append((f"exact:{code}", f"{code} remediation runbook error reference"))

        # Split compound questions on ' and ' or ' plus '
        clauses = re.split(r"\band\b|\bplus\b|\?", query, flags=re.IGNORECASE)
        for clause in clauses:
            cleaned = clause.strip(" ,;.")
            if len(cleaned.split()) < 3:
                continue
            if any(code in cleaned for code in codes) and len(clauses) > 1:
                continue
            label = " ".join(cleaned.split()[:5])
            facets.append((f"topic:{label}", cleaned))

        if not facets:
            facets.append(("topic:primary", query.strip()))
        return facets

    def _grade_coverage(
        self, facets: list[tuple[str, str]], doc_ids: list[str]
    ) -> tuple[list[str], list[tuple[str, str]]]:
        covered: list[str] = []
        missing: list[tuple[str, str]] = []
        docs = [self.hybrid.doc_by_id[d] for d in doc_ids if d in self.hybrid.doc_by_id]

        for label, sub_query in facets:
            if label.startswith("exact:"):
                code = label.split(":", 1)[1].lower()
                found = any(code in f"{d.title} {d.content}".lower() for d in docs)
            else:
                q_vec, _ = self.hybrid.vector.embed(sub_query)
                found = any(
                    self.hybrid.vector.cosine_similarity(
                        q_vec, self.hybrid.vector.embed(f"{d.title} {d.content}")[0]
                    ) >= 0.55
                    for d in docs
                )
            if found:
                covered.append(label)
            else:
                missing.append((label, sub_query))
        return covered, missing

    def _synthesize(self, doc_ids: list[str]) -> str:
        lines: list[str] = []
        for doc_id in doc_ids:
            doc = self.hybrid.doc_by_id[doc_id]
            summary = " ".join(doc.content.splitlines()[:2]).strip()
            lines.append(f"[{doc.doc_id}] {doc.title}: {summary}")
        return " | ".join(lines)

    def run_classic_rag(self, query: str, top_k: int = 2) -> RAGResult:
        """Classic single-shot RAG: one static vector retrieval, no grading or rewriting."""
        t0 = time.perf_counter()
        facets = self._extract_facets(query)
        vec_hits = self.hybrid.search_vector(query, top_k=top_k)
        doc_ids = [h.doc_id for h in vec_hits]
        covered, _ = self._grade_coverage(facets, doc_ids)
        recall = round(len(covered) / max(len(facets), 1), 2)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        steps = (
            AgenticStep(
                step="1. Static Retrieve (Vector Only)",
                status="DONE",
                detail=f"Single-shot cosine search returned top-{top_k} chunks without grading.",
                doc_ids=tuple(doc_ids),
            ),
            AgenticStep(
                step="2. Direct Synthesis",
                status="PARTIAL" if recall < 1.0 else "PASS",
                detail=f"Covered {len(covered)}/{len(facets)} query facets ({int(recall * 100)}% recall).",
                doc_ids=tuple(doc_ids),
            ),
        )
        return RAGResult(
            mode="classic_rag",
            query=query,
            retrieved_docs=tuple(doc_ids),
            facets_expected=tuple(f[0] for f in facets),
            facets_covered=tuple(covered),
            facet_recall=recall,
            answer=self._synthesize(doc_ids),
            steps=steps,
            latency_ms=elapsed_ms,
        )

    def run_agentic_rag(self, query: str, top_k: int = 2) -> RAGResult:
        """Agentic RAG: Plan -> Hybrid RRF -> Grade -> Decompose/Rewrite -> Re-Retrieve -> Synthesize."""
        t0 = time.perf_counter()
        steps: list[AgenticStep] = []

        # 1. Plan
        facets = self._extract_facets(query)
        steps.append(
            AgenticStep(
                step="1. Plan Query Facets",
                status="PASS",
                detail=f"Detected {len(facets)} facet(s): " + ", ".join(f[0] for f in facets),
                doc_ids=(),
            )
        )

        # 2. Initial Hybrid RRF Retrieve (strict top-1 seed to force grading on compound queries)
        initial_hits = self.hybrid.search_hybrid_rrf(query, top_k=1 if len(facets) > 1 else top_k)
        collected: list[str] = [h.doc_id for h in initial_hits]
        steps.append(
            AgenticStep(
                step="2. Initial Hybrid RRF Retrieve",
                status="DONE",
                detail=f"BM25 + Vector RRF (k={self.hybrid.rrf_k}) returned {collected}.",
                doc_ids=tuple(collected),
            )
        )

        # 3. Grade Relevance
        covered, missing = self._grade_coverage(facets, collected)
        steps.append(
            AgenticStep(
                step="3. Grade Chunk Relevance",
                status="PASS" if not missing else "REWRITE",
                detail=(
                    f"Covered {len(covered)}/{len(facets)} facets."
                    + (f" Missing: {', '.join(m[0] for m in missing)}." if missing else " All facets verified.")
                ),
                doc_ids=tuple(collected),
            )
        )

        # 4. Decompose & Re-Retrieve missing facets
        if missing:
            rewritten_docs: list[str] = []
            for label, sub_query in missing:
                sub_hits = self.hybrid.search_hybrid_rrf(sub_query, top_k=1)
                for hit in sub_hits:
                    if hit.doc_id not in collected:
                        collected.append(hit.doc_id)
                    rewritten_docs.append(hit.doc_id)
            steps.append(
                AgenticStep(
                    step="4. Rewrite & Re-Retrieve (Hybrid RRF)",
                    status="PASS",
                    detail=f"Ran {len(missing)} targeted sub-query(ies) -> added {rewritten_docs}.",
                    doc_ids=tuple(rewritten_docs),
                )
            )
            covered, missing = self._grade_coverage(facets, collected)

        # 5. Synthesize Grounded Answer
        recall = round(len(covered) / max(len(facets), 1), 2)
        steps.append(
            AgenticStep(
                step="5. Synthesize Grounded Answer",
                status="PASS" if recall == 1.0 else "PARTIAL",
                detail=f"Verified {len(covered)}/{len(facets)} facets ({int(recall * 100)}% recall) with citations {collected}.",
                doc_ids=tuple(collected),
            )
        )

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return RAGResult(
            mode="agentic_rag",
            query=query,
            retrieved_docs=tuple(collected),
            facets_expected=tuple(f[0] for f in facets),
            facets_covered=tuple(covered),
            facet_recall=recall,
            answer=self._synthesize(collected),
            steps=tuple(steps),
            latency_ms=elapsed_ms,
        )
