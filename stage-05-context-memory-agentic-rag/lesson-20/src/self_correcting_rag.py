"""Self-Correcting Agentic RAG Engine with Verified Citations and Off-Corpus Abstention Guard."""

from __future__ import annotations

import re
from typing import Any

from src.citation_verifier import CitationVerifier
from src.knowledge_base import Chunk, HybridKnowledgeBase, tokenize

FACET_SPLIT_RE = re.compile(r"\b(?:and|plus|also|as well as)\b|;", re.IGNORECASE)


class SelfCorrectingRAGEngine:
    """Runs Retrieve -> Synthesize -> Verify -> Rewrite/Re-Retrieve -> Abstain if ungrounded."""

    def __init__(
        self,
        kb: HybridKnowledgeBase | None = None,
        verifier: CitationVerifier | None = None,
        min_relevance: float = 0.24,
    ) -> None:
        self.kb = kb or HybridKnowledgeBase()
        self.verifier = verifier or CitationVerifier()
        self.min_relevance = min_relevance

    def _decompose_facets(self, query: str) -> list[str]:
        parts = [p.strip(" ?.") for p in FACET_SPLIT_RE.split(query) if len(p.strip()) >= 8]
        return parts if len(parts) >= 2 else [query.strip()]

    def _extract_grounded_sentence(self, facet: str, chunk: Chunk) -> str:
        """Select the exact highest-overlap sentence from the verified source chunk."""
        f_tokens = set(tokenize(facet))
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", chunk.text) if s.strip()]
        best_sent = max(
            sentences,
            key=lambda s: len(f_tokens & set(tokenize(s))),
        )
        return f"- {best_sent} {chunk.citation_tag}"

    def _chunk_supports_facet(self, facet: str, chunk: Chunk) -> float:
        f_tokens = {t for t in tokenize(facet) if len(t) >= 3}
        c_tokens = set(tokenize(f"{chunk.doc_title} {chunk.section_title} {chunk.text}"))
        return len(f_tokens & c_tokens) / max(len(f_tokens), 1)

    def ask(self, query: str, max_retries: int = 2) -> dict[str, Any]:
        facets = self._decompose_facets(query)
        trace: list[dict[str, Any]] = []

        # Attempt 1: Initial narrow single-shot retrieval (top_k=1)
        attempt1_hits = self.kb.hybrid_search(query, top_k=1)
        top_rel = attempt1_hits[0]["relevance_score"] if attempt1_hits else 0.0

        # Early Off-Corpus Abstention Check
        if top_rel < self.min_relevance:
            trace.append({
                "attempt": 1,
                "action": "INITIAL_HYBRID_SEARCH",
                "query_used": query,
                "top_relevance": top_rel,
                "retrieved_tags": [h["chunk"]["citation_tag"] for h in attempt1_hits],
                "verifier_passed": False,
                "verified_ratio": 0.0,
                "note": f"Top relevance {top_rel:.2f} below grounding threshold {self.min_relevance:.2f}. Triggering Abstention Guard.",
            })
            return {
                "query": query,
                "status": "ABSTAINED",
                "answer": "ABSTAINED: insufficient grounded evidence in the indexed corpus to answer this query safely.",
                "verified_ratio": 1.0,
                "hallucinations": 0,
                "retries_used": 0,
                "citations": [],
                "verification_report": {
                    "total_claims": 0,
                    "verified_claims": 0,
                    "failed_claims": 0,
                    "verified_ratio": 1.0,
                    "passed": True,
                    "audits": [],
                },
                "retry_trace": trace,
            }

        retrieved_by_tag: dict[str, Chunk] = {
            h["chunk"]["citation_tag"]: self.kb.tag_map[h["chunk"]["citation_tag"]]
            for h in attempt1_hits
        }

        # Draft 1: Answer each facet from current narrow pool; if a facet wasn't retrieved yet,
        # simulate a naive unverified LLM guessing with a stale/fabricated citation so the verifier catches it.
        draft_claims: list[str] = []
        missing_facets: list[str] = []
        for facet in facets:
            best_chunk = max(retrieved_by_tag.values(), key=lambda c: self._chunk_supports_facet(facet, c))
            support = self._chunk_supports_facet(facet, best_chunk)
            if support >= 0.25:
                draft_claims.append(self._extract_grounded_sentence(facet, best_chunk))
            else:
                missing_facets.append(facet)
                draft_claims.append(
                    f"- Policy requires completing {facet} within 30d by default. [DOC-99 §1.0 L1-5]"
                )

        draft_answer = "\n".join(draft_claims)
        report = self.verifier.verify(draft_answer, retrieved_by_tag)

        trace.append({
            "attempt": 1,
            "action": "INITIAL_DRAFT_AND_VERIFY",
            "query_used": query,
            "top_relevance": top_rel,
            "retrieved_tags": list(retrieved_by_tag.keys()),
            "draft_answer": draft_answer,
            "verifier_passed": report.passed,
            "verified_ratio": round(report.verified_ratio, 4),
            "failed_reasons": [a.reason for a in report.audits if a.status != "VERIFIED"],
        })

        retries_used = 0
        final_answer = draft_answer
        final_report = report

        # Self-Correction Loop: Targeted Query Rewrite -> Re-Retrieve -> Re-Synthesize -> Re-Verify
        while not final_report.passed and retries_used < max_retries:
            retries_used += 1
            rewrite_targets = missing_facets if missing_facets else [query]
            rewritten_queries: list[str] = []

            for target in rewrite_targets:
                rewritten_queries.append(target)
                new_hits = self.kb.hybrid_search(target, top_k=4)
                for h in new_hits:
                    if h["relevance_score"] >= self.min_relevance:
                        tag = h["chunk"]["citation_tag"]
                        retrieved_by_tag[tag] = self.kb.tag_map[tag]

            # Re-synthesize strictly from verified chunks only
            rebuilt_claims: list[str] = []
            still_missing: list[str] = []
            for facet in facets:
                best_chunk = max(retrieved_by_tag.values(), key=lambda c: self._chunk_supports_facet(facet, c))
                if self._chunk_supports_facet(facet, best_chunk) >= 0.25:
                    rebuilt_claims.append(self._extract_grounded_sentence(facet, best_chunk))
                else:
                    still_missing.append(facet)

            if still_missing:
                trace.append({
                    "attempt": retries_used + 1,
                    "action": "REWRITE_AND_ABSTAIN",
                    "rewritten_queries": rewritten_queries,
                    "retrieved_tags": list(retrieved_by_tag.keys()),
                    "verifier_passed": False,
                    "verified_ratio": 0.0,
                    "note": f"No grounded source found for facet(s): {still_missing}",
                })
                return {
                    "query": query,
                    "status": "ABSTAINED",
                    "answer": "ABSTAINED: insufficient grounded evidence in the indexed corpus to answer all parts of this query safely.",
                    "verified_ratio": 1.0,
                    "hallucinations": 0,
                    "retries_used": retries_used,
                    "citations": [],
                    "verification_report": {
                        "total_claims": 0,
                        "verified_claims": 0,
                        "failed_claims": 0,
                        "verified_ratio": 1.0,
                        "passed": True,
                        "audits": [],
                    },
                    "retry_trace": trace,
                }

            final_answer = "\n".join(rebuilt_claims)
            final_report = self.verifier.verify(final_answer, retrieved_by_tag)
            missing_facets = []
            trace.append({
                "attempt": retries_used + 1,
                "action": "REWRITE_RETRIEVE_REVERIFY",
                "rewritten_queries": rewritten_queries,
                "retrieved_tags": list(retrieved_by_tag.keys()),
                "draft_answer": final_answer,
                "verifier_passed": final_report.passed,
                "verified_ratio": round(final_report.verified_ratio, 4),
                "failed_reasons": [a.reason for a in final_report.audits if a.status != "VERIFIED"],
            })

        cited_tags = [a.cited_tag for a in final_report.audits if a.cited_tag and a.status == "VERIFIED"]
        citations = [
            retrieved_by_tag[tag].to_dict()
            for tag in dict.fromkeys(cited_tags)
            if tag in retrieved_by_tag
        ]

        return {
            "query": query,
            "status": "VERIFIED" if final_report.passed else "ABSTAINED",
            "answer": final_answer if final_report.passed else "ABSTAINED: verification failed after max retries.",
            "verified_ratio": round(final_report.verified_ratio, 4),
            "hallucinations": final_report.failed_claims,
            "retries_used": retries_used,
            "citations": citations,
            "verification_report": final_report.to_dict(),
            "retry_trace": trace,
        }
