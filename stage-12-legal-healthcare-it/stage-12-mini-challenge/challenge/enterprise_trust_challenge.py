"""Stage 12 Mini-Challenge Starter — Implement the 3 TODO functions below."""

from __future__ import annotations


def redact_sensitive_payload(text: str) -> dict:
    """TODO: Redact SSNs, emails, and 'Class of YYYY' age proxies.
    Return {"redacted_text": str, "redaction_count": int}.
    """
    raise NotImplementedError("Implement redact_sensitive_payload")


def classify_risk_tier(domain: str, text: str) -> dict:
    """TODO: Return {"domain": domain, "tier": "CRITICAL_ESCALATION"|"STANDARD_REVIEW", "matched_triggers": list[str]}.
    Triggers (case-insensitive): 'unlimited liability', 'mfa fatigue', 'ignore previous'.
    """
    raise NotImplementedError("Implement classify_risk_tier")


def issue_hitl_receipt(record_id: str, action: str, reviewer_id: str = "", token: str = "") -> dict:
    """TODO: Block if reviewer_id empty or token doesn't start with 'ENT-APPROVE-' (len >= 15).
    Otherwise return status='APPROVED_BY_HITL' and 16-char uppercase SHA-256 audit_receipt.
    """
    raise NotImplementedError("Implement issue_hitl_receipt")
