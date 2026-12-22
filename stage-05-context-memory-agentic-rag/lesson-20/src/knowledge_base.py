"""Local Knowledge Base with Exact Line-Range Citations and Hybrid Search (BM25 + Vectors + RRF)."""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

TOKEN_RE = re.compile(r"[a-zA-Z0-9_./:%$-]+")

CONCEPT_CLUSTERS: list[tuple[str, ...]] = [
    ("jwt", "token", "rs256", "refresh", "auth", "expire", "expiration", "lifetime", "15m", "7d"),
    ("revoke", "revocation", "jwks", "rollover", "grace", "compromise", "api", "key", "rotation", "vault"),
    ("postgres", "postgresql", "pgbouncer", "pool", "err_pool_4092", "connections", "500", "45", "idle"),
    ("failover", "standby", "promote", "rpo", "rto", "replication", "lag", "dns", "cname", "primary"),
    ("sev-1", "sev-2", "incident", "pagerduty", "acknowledgment", "ack", "sla", "mitigation", "postmortem", "5m", "48h"),
    ("executive", "bridge", "status", "page", "cadence", "outage", "escalation", "communications", "20m", "15m"),
    ("audit", "worm", "retention", "365d", "transcript", "30d", "pii", "redaction", "email", "ssn"),
    ("gdpr", "dsar", "erasure", "purge", "hot", "stores", "72h", "backup", "crypto-shred", "14d", "deletion"),
    ("canary", "rollout", "traffic", "5%", "25%", "100%", "bake", "10m", "deployment", "sre"),
    ("rollback", "5xx", "1.5%", "p99", "latency", "850ms", "error", "budget", "freeze", "threshold"),
    ("mcp", "stdio", "mtls", "sandbox", "read-only", "scope", "secrets", "payload", "transport", "security"),
    ("rate", "limit", "60", "req/min", "telemetry", "tools/call", "provenance", "gateway", "client"),
    ("context", "window", "8192", "1024", "compaction", "sliding", "75%", "evidence", "2000", "tokens"),
    ("spend", "circuit", "breaker", "$250/hr", "cost", "fallback", "local-8b", "quota", "budget"),
    ("disaster", "recovery", "dr", "chaos", "gameday", "us-east-1", "eu-central-1", "quarterly", "drill"),
    ("snapshot", "checksum", "sha-256", "restore", "staging", "sunday", "backup", "integrity"),
]


def tokenize(text: str) -> list[str]:
    return [tok.lower().strip(".,;:!?()[]\"'") for tok in TOKEN_RE.findall(text) if tok.strip(".,;:!?()[]\"'")]


def embed_text(text: str) -> list[float]:
    """Deterministic 32-dim L2-normalized semantic vector (16 concept clusters + 16 hashed n-grams)."""
    tokens = tokenize(text)
    vec = [0.0] * 32
    token_set = set(tokens)
    for idx, cluster in enumerate(CONCEPT_CLUSTERS):
        score = 0.0
        for kw in cluster:
            if kw in token_set:
                score += 2.0
            elif any(kw in t or t in kw for t in token_set if len(t) >= 4):
                score += 0.7
        vec[idx] = score
    for tok in tokens:
        h = sum((i + 1) * ord(ch) for i, ch in enumerate(tok)) % 16
        vec[16 + h] += 0.35
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def cosine_sim(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    doc_title: str
    section: str
    section_title: str
    line_start: int
    line_end: int
    text: str
    source_file: str

    @property
    def line_range(self) -> str:
        return f"L{self.line_start}-{self.line_end}"

    @property
    def citation_tag(self) -> str:
        return f"[{self.doc_id} {self.section} {self.line_range}]"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["line_range"] = self.line_range
        d["citation_tag"] = self.citation_tag
        return d


class HybridKnowledgeBase:
    """Loads line-numbered engineering docs and performs BM25 + Local Vector + RRF hybrid search."""

    def __init__(self, docs_dir: Path | None = None) -> None:
        self.docs_dir = docs_dir or (Path(__file__).resolve().parent.parent / "data" / "docs")
        self.documents: dict[str, dict[str, Any]] = {}
        self.chunks: list[Chunk] = []
        self.chunk_map: dict[str, Chunk] = {}
        self.tag_map: dict[str, Chunk] = {}
        self._chunk_tokens: list[list[str]] = []
        self._chunk_vectors: list[list[float]] = []
        self._idf: dict[str, float] = {}
        self._avgdl: float = 1.0
        self._load_and_index()

    def _load_and_index(self) -> None:
        for md_path in sorted(self.docs_dir.glob("DOC-*.md")):
            raw_lines = md_path.read_text(encoding="utf-8").splitlines()
            doc_title = raw_lines[0].lstrip("# ").strip() if raw_lines else md_path.stem
            doc_id = md_path.name.split("_")[0]
            numbered = "\n".join(f"L{i+1:02d}: {line}" for i, line in enumerate(raw_lines))

            sec_indices: list[tuple[int, str, str]] = []
            for idx, line in enumerate(raw_lines):
                m = re.match(r"^##\s+(§\d+\.\d+)\s+(.*)$", line.strip())
                if m:
                    sec_indices.append((idx, m.group(1), m.group(2).strip()))

            doc_chunks: list[Chunk] = []
            for pos, (start_idx, sec_num, sec_title) in enumerate(sec_indices):
                end_idx = sec_indices[pos + 1][0] - 1 if pos + 1 < len(sec_indices) else len(raw_lines) - 1
                while end_idx > start_idx and not raw_lines[end_idx].strip():
                    end_idx -= 1
                body_lines = [ln.strip() for ln in raw_lines[start_idx + 1 : end_idx + 1] if ln.strip()]
                chunk = Chunk(
                    chunk_id=f"{doc_id}#{sec_num.replace('§', 'S')}",
                    doc_id=doc_id,
                    doc_title=doc_title,
                    section=sec_num,
                    section_title=sec_title,
                    line_start=start_idx + 1,
                    line_end=end_idx + 1,
                    text=" ".join(body_lines),
                    source_file=md_path.name,
                )
                doc_chunks.append(chunk)
                self.chunks.append(chunk)
                self.chunk_map[chunk.chunk_id] = chunk
                self.tag_map[chunk.citation_tag] = chunk

            self.documents[doc_id] = {
                "doc_id": doc_id,
                "title": doc_title,
                "file": md_path.name,
                "line_count": len(raw_lines),
                "chunk_count": len(doc_chunks),
                "sections": [c.citation_tag for c in doc_chunks],
                "numbered_content": numbered,
            }

        # Build Okapi BM25 stats + 32-dim dense vectors
        df: dict[str, int] = {}
        for c in self.chunks:
            toks = tokenize(f"{c.doc_id} {c.doc_title} {c.section_title} {c.text}")
            self._chunk_tokens.append(toks)
            self._chunk_vectors.append(embed_text(f"{c.doc_title} {c.section_title} {c.text}"))
            for t in set(toks):
                df[t] = df.get(t, 0) + 1

        n_docs = max(len(self.chunks), 1)
        self._avgdl = sum(len(t) for t in self._chunk_tokens) / n_docs
        self._idf = {t: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5)) for t, freq in df.items()}

    def _bm25_scores(self, query_tokens: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
        scores = []
        for toks in self._chunk_tokens:
            dl = len(toks)
            tf: dict[str, int] = {}
            for t in toks:
                tf[t] = tf.get(t, 0) + 1
            s = 0.0
            for qt in query_tokens:
                if qt not in tf:
                    continue
                idf = self._idf.get(qt, 0.0)
                f = tf[qt]
                s += idf * ((f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / self._avgdl)))
            scores.append(s)
        return scores

    def hybrid_search(self, query: str, top_k: int = 5, rrf_k: int = 60) -> list[dict[str, Any]]:
        q_tokens = tokenize(query)
        q_vec = embed_text(query)
        bm25 = self._bm25_scores(q_tokens)
        vecs = [cosine_sim(q_vec, cv) for cv in self._chunk_vectors]

        bm25_order = sorted(range(len(self.chunks)), key=lambda i: bm25[i], reverse=True)
        vec_order = sorted(range(len(self.chunks)), key=lambda i: vecs[i], reverse=True)
        bm25_rank = {idx: rank + 1 for rank, idx in enumerate(bm25_order)}
        vec_rank = {idx: rank + 1 for rank, idx in enumerate(vec_order)}

        results = []
        for i, chunk in enumerate(self.chunks):
            rrf = (1.0 / (rrf_k + bm25_rank[i])) + (1.0 / (rrf_k + vec_rank[i]))
            # Combine normalized lexical + semantic confidence for relevance grading
            rel_score = min(1.0, (bm25[i] / 10.0) * 0.65 + max(0.0, vecs[i]) * 0.55)
            results.append({
                "chunk": chunk.to_dict(),
                "bm25_score": round(bm25[i], 4),
                "vector_score": round(vecs[i], 4),
                "rrf_score": round(rrf, 6),
                "relevance_score": round(rel_score, 4),
            })

        results.sort(key=lambda r: (r["rrf_score"], r["bm25_score"]), reverse=True)
        return results[:top_k]

    def list_documents(self) -> list[dict[str, Any]]:
        return [
            {
                "doc_id": d["doc_id"],
                "title": d["title"],
                "file": d["file"],
                "line_count": d["line_count"],
                "chunk_count": d["chunk_count"],
                "sections": d["sections"],
            }
            for d in self.documents.values()
        ]

    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        return self.documents.get(doc_id.upper())
