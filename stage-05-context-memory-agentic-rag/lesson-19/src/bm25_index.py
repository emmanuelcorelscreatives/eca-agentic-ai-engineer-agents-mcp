"""Pure-Python Okapi BM25 lexical search index (exact keywords & error codes)."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from src.corpus import Document, tokenize


@dataclass(frozen=True)
class SearchHit:
    doc_id: str
    title: str
    category: str
    score: float
    rank: int
    matched_terms: tuple[str, ...]
    snippet: str


class BM25Index:
    """Okapi BM25 index with term-frequency saturation (k1) and length norm (b)."""

    def __init__(self, documents: list[Document], k1: float = 1.5, b: float = 0.75) -> None:
        self.documents = documents
        self.k1 = k1
        self.b = b
        self.doc_count = len(documents)
        self.doc_freqs: Counter[str] = Counter()
        self.term_freqs: list[Counter[str]] = []
        self.doc_lengths: list[int] = []

        for doc in documents:
            full_text = f"{doc.title} {' '.join(doc.tags)} {doc.content}"
            tokens = tokenize(full_text)
            tf = Counter(tokens)
            self.term_freqs.append(tf)
            self.doc_lengths.append(len(tokens))
            for term in tf:
                self.doc_freqs[term] += 1

        self.avg_doc_len = (
            sum(self.doc_lengths) / self.doc_count if self.doc_count else 1.0
        )

    def _idf(self, term: str) -> float:
        df = self.doc_freqs.get(term, 0)
        if df == 0:
            return 0.0
        return math.log((self.doc_count - df + 0.5) / (df + 0.5) + 1.0)

    def search(self, query: str, top_k: int = 5) -> list[SearchHit]:
        query_terms = list(dict.fromkeys(tokenize(query)))
        scored: list[tuple[float, int, list[str]]] = []

        for idx, doc in enumerate(self.documents):
            tf_map = self.term_freqs[idx]
            dl = self.doc_lengths[idx]
            score = 0.0
            matched: list[str] = []
            for term in query_terms:
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                matched.append(term)
                idf = self._idf(term)
                denom = tf + self.k1 * (1.0 - self.b + self.b * (dl / self.avg_doc_len))
                score += idf * ((tf * (self.k1 + 1.0)) / denom)
            if score > 0.0:
                scored.append((score, idx, matched))

        scored.sort(key=lambda item: (-item[0], self.documents[item[1]].doc_id))
        hits: list[SearchHit] = []
        for rank, (score, idx, matched) in enumerate(scored[:top_k], start=1):
            doc = self.documents[idx]
            snippet = doc.content.splitlines()[0][:140]
            hits.append(
                SearchHit(
                    doc_id=doc.doc_id,
                    title=doc.title,
                    category=doc.category,
                    score=round(score, 4),
                    rank=rank,
                    matched_terms=tuple(matched),
                    snippet=snippet,
                )
            )
        return hits
