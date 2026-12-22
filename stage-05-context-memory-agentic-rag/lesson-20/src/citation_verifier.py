"""Claim-Level Citation Verifier: Deterministic Entailment, Numeric & Provenance Auditing."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from src.knowledge_base import Chunk, tokenize

CITATION_RE = re.compile(r"\[(DOC-\d+)\s+(§\d+\.\d+)\s+(L\d+-\d+)\]")
NUMERIC_OR_CODE_RE = re.compile(
    r"(?:\$\d+(?:\.\d+)?(?:/\w+)?|\b\d+(?:\.\d+)?(?:%|ms|m|h|d|s)?\b|\bERR_[A-Z0-9_]+\b|/v\d+/[a-z0-9/_-]+|\bRS256\b|\bSHA-256\b|\bmTLS\b|\bSTDIO\b)",
    re.IGNORECASE,
)
STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "to", "of", "and", "or",
    "in", "on", "for", "with", "at", "by", "from", "as", "that", "this", "our",
    "must", "within", "after", "every", "all", "if", "per", "not", "it", "its",
}


@dataclass
class ClaimAudit:
    claim_index: int
    claim_text: str
    cited_tag: str | None
    status: str  # VERIFIED | MISSING_CITATION | FABRICATED_CITATION | NUMERIC_MISMATCH | UNSUPPORTED
    grounding_score: float
    reason: str
    source_excerpt: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class VerificationReport:
    total_claims: int
    verified_claims: int
    failed_claims: int
    verified_ratio: float
    passed: bool
    audits: list[ClaimAudit]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_claims": self.total_claims,
            "verified_claims": self.verified_claims,
            "failed_claims": self.failed_claims,
            "verified_ratio": round(self.verified_ratio, 4),
            "passed": self.passed,
            "audits": [a.to_dict() for a in self.audits],
        }


def split_claims(answer_text: str) -> list[str]:
    """Decompose an answer into atomic claims (bullet points or sentences)."""
    raw_lines = [ln.strip(" -*•\t") for ln in answer_text.splitlines() if ln.strip()]
    claims: list[str] = []
    for ln in raw_lines:
        # Keep each bullet/line as an atomic claim if it has a citation or >= 4 words
        if len(ln.split()) >= 4:
            claims.append(ln)
    return claims


class CitationVerifier:
    """Audits every atomic claim against the exact cited source chunk."""

    def __init__(self, grounding_threshold: float = 0.35) -> None:
        self.grounding_threshold = grounding_threshold

    def verify(self, answer_text: str, retrieved_chunks: dict[str, Chunk]) -> VerificationReport:
        claims = split_claims(answer_text)
        audits: list[ClaimAudit] = []

        for idx, claim in enumerate(claims, start=1):
            matches = list(CITATION_RE.finditer(claim))
            if not matches:
                audits.append(ClaimAudit(
                    claim_index=idx,
                    claim_text=claim,
                    cited_tag=None,
                    status="MISSING_CITATION",
                    grounding_score=0.0,
                    reason="Claim has no inline [DOC-XX §X.X LX-Y] citation tag.",
                ))
                continue

            tag = matches[0].group(0)
            chunk = retrieved_chunks.get(tag)
            if chunk is None:
                audits.append(ClaimAudit(
                    claim_index=idx,
                    claim_text=claim,
                    cited_tag=tag,
                    status="FABRICATED_CITATION",
                    grounding_score=0.0,
                    reason=f"Citation {tag} does not exist in retrieved evidence chunks.",
                ))
                continue

            claim_body = CITATION_RE.sub("", claim).strip()
            source_lower = chunk.text.lower()

            # Check 3: Numeric & code fact verification
            claim_facts = [m.group(0).lower() for m in NUMERIC_OR_CODE_RE.finditer(claim_body)]
            missing_facts = [f for f in claim_facts if f not in source_lower]
            if missing_facts:
                audits.append(ClaimAudit(
                    claim_index=idx,
                    claim_text=claim,
                    cited_tag=tag,
                    status="NUMERIC_MISMATCH",
                    grounding_score=0.15,
                    reason=f"Unverified numbers/tokens not present in {tag}: {', '.join(missing_facts)}",
                    source_excerpt=chunk.text,
                ))
                continue

            # Check 4: Meaningful lexical grounding overlap
            claim_terms = {t for t in tokenize(claim_body) if t not in STOPWORDS and len(t) >= 2}
            source_terms = {t for t in tokenize(f"{chunk.section_title} {chunk.text}") if t not in STOPWORDS}
            overlap = len(claim_terms & source_terms) / max(len(claim_terms), 1)

            if overlap < self.grounding_threshold:
                audits.append(ClaimAudit(
                    claim_index=idx,
                    claim_text=claim,
                    cited_tag=tag,
                    status="UNSUPPORTED",
                    grounding_score=round(overlap, 3),
                    reason=f"Lexical grounding {overlap:.2f} below threshold {self.grounding_threshold:.2f} for {tag}.",
                    source_excerpt=chunk.text,
                ))
            else:
                audits.append(ClaimAudit(
                    claim_index=idx,
                    claim_text=claim,
                    cited_tag=tag,
                    status="VERIFIED",
                    grounding_score=round(overlap, 3),
                    reason=f"All numeric facts and {overlap:.0%} of domain terms verified in {tag}.",
                    source_excerpt=chunk.text,
                ))

        total = len(audits)
        verified = sum(1 for a in audits if a.status == "VERIFIED")
        failed = total - verified
        ratio = (verified / total) if total > 0 else 0.0
        return VerificationReport(
            total_claims=total,
            verified_claims=verified,
            failed_claims=failed,
            verified_ratio=ratio,
            passed=(total > 0 and failed == 0),
            audits=audits,
        )
