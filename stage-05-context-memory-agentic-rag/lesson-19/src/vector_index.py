"""Deterministic local dense semantic vector index (zero external API keys)."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass

from src.corpus import Document

# 16 domain concept dimensions capturing synonyms and paraphrases
CONCEPT_AXES: tuple[tuple[str, set[str]], ...] = (
    ("db_pooling", {"database", "postgres", "postgresql", "pgbouncer", "pool", "pooler", "connections", "connection", "exhausted", "leaked", "transactions", "idle", "sqlalchemy", "slots"}),
    ("mcp_protocol", {"mcp", "protocol", "schema", "parameter", "parameters", "json", "throttling", "throttle", "rate", "limit", "retry", "backoff", "handshake", "streamable", "gateway"}),
    ("oauth_rotation", {"oauth", "oauth2", "bearer", "jwt", "jwks", "signing", "keys", "key", "rotation", "rotate", "grace", "compromised", "revoke", "credentials", "authentication"}),
    ("context_budget", {"context", "window", "token", "tokens", "budget", "compaction", "compact", "sliding", "rot", "summaries", "summary", "invariants", "ceiling", "prompt"}),
    ("memory_sqlite", {"memory", "persistent", "sqlite", "wal", "restart", "restarts", "vanish", "session", "preferences", "audit", "remember", "ram"}),
    ("canary_rollback", {"canary", "rollback", "revert", "rollout", "release", "deployment", "deploy", "5xx", "threshold", "baseline", "green", "postmortem", "slo", "promotion"}),
    ("tail_latency", {"latency", "p99", "p95", "tail", "slow", "sluggish", "replies", "cold", "starts", "start", "warm", "warming", "spikes", "spike", "responsiveness", "bottlenecks", "keep-alive", "async", "speed"}),
    ("prompt_defense", {"injection", "untrusted", "delimiters", "fencing", "guardrails", "privilege", "destructive", "approval", "hitl", "human", "defending", "malicious"}),
    ("dense_vectors", {"dense", "vector", "vectors", "embedding", "embeddings", "cosine", "similarity", "semantic", "geometric", "synonyms", "paraphrases", "normalized", "unit"}),
    ("lexical_bm25", {"bm25", "okapi", "lexical", "idf", "saturation", "frequency", "identifiers", "exact", "symbols", "sku", "flags", "keywords"}),
    ("hybrid_rrf", {"rrf", "reciprocal", "fusion", "hybrid", "merge", "ranked", "calibration", "unbounded", "scales", "combine"}),
    ("agentic_loop", {"agentic", "single-shot", "static", "decompose", "decomposition", "rewrite", "grading", "grader", "facets", "citations", "synthesize", "routing", "loop"}),
    ("redis_cache", {"redis", "cache", "stampede", "eviction", "lru", "ttl", "jitter", "thundering", "herd", "coalescing", "fragmentation", "expirations"}),
    ("otel_tracing", {"opentelemetry", "otel", "tracing", "traces", "spans", "span", "observability", "telemetry", "correlating", "pinpoint"}),
    ("incident_ops", {"incident", "runbook", "remediation", "outage", "mitigation", "recovery", "alerts", "alerting", "prometheus"}),
    ("error_handling", {"error", "errors", "failure", "failures", "invalid", "timeout", "exceeded", "broken", "fix", "patch"}),
)

# Keep opaque error codes (like ERR_POOL_4092, MCP-E-301) intact so semantic vectors do not cheat on exact IDs
WORD_RE = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")


@dataclass(frozen=True)
class VectorHit:
    doc_id: str
    title: str
    category: str
    score: float
    rank: int
    top_concepts: tuple[str, ...]
    snippet: str


class LocalVectorIndex:
    """32-dim deterministic L2-normalized semantic embeddings + cosine similarity."""

    def __init__(self, documents: list[Document], hash_dims: int = 16) -> None:
        self.documents = documents
        self.concept_dims = len(CONCEPT_AXES)
        self.hash_dims = hash_dims
        self.dim = self.concept_dims + self.hash_dims
        self.doc_vectors: list[list[float]] = []
        self.doc_concepts: list[tuple[str, ...]] = []

        for doc in documents:
            vec, concepts = self.embed(f"{doc.title} {' '.join(doc.tags)} {doc.content}")
            self.doc_vectors.append(vec)
            self.doc_concepts.append(concepts)

    def embed(self, text: str) -> tuple[list[float], tuple[str, ...]]:
        words = WORD_RE.findall(text.lower())
        vec = [0.0] * self.dim
        active_concepts: list[tuple[float, str]] = []

        # 1) Semantic concept axes (handles paraphrases & synonyms)
        for idx, (axis_name, vocab) in enumerate(CONCEPT_AXES):
            hits = sum(1 for w in words if w in vocab)
            if hits > 0:
                weight = math.log1p(hits) * 1.6
                vec[idx] = weight
                active_concepts.append((weight, axis_name))

        # 2) Lightweight character 4-gram hash projection (excludes opaque numeric codes)
        clean = " ".join(w for w in words if not any(ch.isdigit() for ch in w))
        for i in range(max(0, len(clean) - 3)):
            gram = clean[i : i + 4]
            digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=2).digest()
            bucket = self.concept_dims + (digest[0] % self.hash_dims)
            sign = 1.0 if (digest[1] & 1) == 0 else -1.0
            vec[bucket] += sign * 0.08

        # 3) L2 normalize to unit hypersphere
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        unit_vec = [v / norm for v in vec]
        active_concepts.sort(reverse=True)
        top_names = tuple(name for _, name in active_concepts[:3])
        return unit_vec, top_names

    @staticmethod
    def cosine_similarity(a: list[float], b: list[float]) -> float:
        return sum(x * y for x, y in zip(a, b))

    def search(self, query: str, top_k: int = 5) -> list[VectorHit]:
        q_vec, _ = self.embed(query)
        scored: list[tuple[float, int]] = []
        for idx, d_vec in enumerate(self.doc_vectors):
            sim = self.cosine_similarity(q_vec, d_vec)
            if sim > 0.01:
                scored.append((sim, idx))

        scored.sort(key=lambda item: (-item[0], self.documents[item[1]].doc_id))
        hits: list[VectorHit] = []
        for rank, (sim, idx) in enumerate(scored[:top_k], start=1):
            doc = self.documents[idx]
            hits.append(
                VectorHit(
                    doc_id=doc.doc_id,
                    title=doc.title,
                    category=doc.category,
                    score=round(sim, 4),
                    rank=rank,
                    top_concepts=self.doc_concepts[idx],
                    snippet=doc.content.splitlines()[0][:140],
                )
            )
        return hits
