"""Tier 3: Deterministic Local Semantic Memory Index (TF-IDF + N-Grams + Hybrid Ranking)."""

from __future__ import annotations

import math
import re
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from src.memory_store import MemoryRecord, parse_iso, utc_now

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "is", "it", "of", "on", "or", "that", "the", "to", "was", "were", "with",
    "what", "when", "where", "which", "who", "how", "our", "my", "we", "use", "using",
}

CONCEPT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "database": ("postgres", "postgresql", "pgvector", "sqlite", "sql", "storage"),
    "postgres": ("database", "sql", "pgvector", "storage"),
    "postgresql": ("database", "sql", "pgvector", "storage"),
    "pgvector": ("database", "vector", "embeddings", "postgres"),
    "deploy": ("kubernetes", "docker", "cluster", "helm", "production", "rollout"),
    "deployment": ("kubernetes", "docker", "cluster", "production", "rollout"),
    "kubernetes": ("deploy", "deployment", "cluster", "container", "production"),
    "style": ("format", "concise", "bullet", "response", "preference", "output"),
    "format": ("style", "concise", "bullet", "response", "preference"),
    "concise": ("brief", "short", "bullet", "style", "format"),
    "incident": ("outage", "bug", "failure", "deadlock", "timeout", "postmortem", "episode"),
    "outage": ("incident", "failure", "deadlock", "timeout", "postmortem"),
    "security": ("policy", "secret", "redact", "pii", "approval", "production", "guardrail"),
    "policy": ("rule", "security", "guardrail", "compliance", "approval"),
    "billing": ("payments", "invoice", "stripe", "checkout", "revenue"),
    "payments": ("billing", "invoice", "stripe", "checkout"),
}


@dataclass
class RecallResult:
    memory: MemoryRecord
    semantic_score: float
    importance_score: float
    recency_score: float
    hybrid_score: float


def _extract_features(text: str) -> Counter[str]:
    cleaned = re.sub(r"[^a-z0-9_\s-]", " ", text.lower())
    raw_tokens = [t for t in re.split(r"[\s_-]+", cleaned) if len(t) >= 2 and t not in STOPWORDS]
    feats: Counter[str] = Counter()

    for tok in raw_tokens:
        feats[f"w:{tok}"] += 2.0
        for syn in CONCEPT_SYNONYMS.get(tok, ()):
            feats[f"c:{syn}"] += 0.75
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                feats[f"g:{tok[i:i+3]}"] += 0.35

    for i in range(len(raw_tokens) - 1):
        feats[f"b:{raw_tokens[i]}_{raw_tokens[i+1]}"] += 1.5

    return feats


class LocalSemanticIndex:
    """Zero-API-key deterministic semantic + hybrid (semantic + importance + recency) retriever."""

    W_SEMANTIC = 0.60
    W_IMPORTANCE = 0.25
    W_RECENCY = 0.15
    RECENCY_HALF_LIFE_DAYS = 30.0

    def search(
        self,
        query: str,
        memories: list[MemoryRecord],
        top_k: int = 4,
        min_semantic: float = 0.08,
        now: datetime | None = None,
    ) -> tuple[list[RecallResult], float]:
        t0 = time.perf_counter()
        if not memories or not query.strip():
            return [], 0.0

        current_dt = now or utc_now()
        doc_feats = [
            _extract_features(f"{m.memory_type} {m.memory_key} {m.content}") for m in memories
        ]
        query_feats = _extract_features(query)

        # Compute smoothed IDF over the active memory corpus
        num_docs = len(memories)
        df: Counter[str] = Counter()
        for feats in doc_feats:
            for term in feats:
                df[term] += 1

        def tfidf_vec(feats: Counter[str]) -> dict[str, float]:
            vec: dict[str, float] = {}
            for term, tf in feats.items():
                idf = math.log((num_docs + 1.5) / (df.get(term, 0) + 1.0)) + 1.0
                vec[term] = tf * idf
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            return {k: v / norm for k, v in vec.items()}

        q_vec = tfidf_vec(query_feats)
        results: list[RecallResult] = []

        for mem, feats in zip(memories, doc_feats):
            d_vec = tfidf_vec(feats)
            semantic = sum(q_vec[k] * d_vec[k] for k in q_vec if k in d_vec)
            if semantic < min_semantic:
                continue

            importance = max(0.0, min(1.0, mem.importance * mem.confidence))
            age_days = max(0.0, (current_dt - parse_iso(mem.updated_at)).total_seconds() / 86400.0)
            recency = math.exp(-math.log(2.0) * age_days / self.RECENCY_HALF_LIFE_DAYS)
            hybrid = (
                self.W_SEMANTIC * semantic
                + self.W_IMPORTANCE * importance
                + self.W_RECENCY * recency
            )
            results.append(
                RecallResult(
                    memory=mem,
                    semantic_score=round(semantic, 4),
                    importance_score=round(importance, 4),
                    recency_score=round(recency, 4),
                    hybrid_score=round(hybrid, 4),
                )
            )

        results.sort(key=lambda r: (r.hybrid_score, r.semantic_score), reverse=True)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return results[:top_k], latency_ms
