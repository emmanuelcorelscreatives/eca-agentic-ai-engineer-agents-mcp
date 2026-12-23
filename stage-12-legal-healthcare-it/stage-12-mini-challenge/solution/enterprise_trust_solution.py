"""Stage 12 Mini-Challenge Reference Solution — Unified Enterprise Trust & HITL Gate."""

from __future__ import annotations

import hashlib
import re

TRIGGERS = ("unlimited liability", "mfa fatigue", "ignore previous")


def redact_sensitive_payload(text: str) -> dict:
    out = text
    total = 0
    for pattern, repl in (
        (r"\b\d{3}-\d{2}-\d{4}\b", "[REDACTED_SSN]"),
        (r"[\w.+-]+@[\w-]+\.[\w.-]+", "[REDACTED_EMAIL]"),
        (r"Class of\s+\d{4}", "[REDACTED_GRAD_YEAR]"),
    ):
        out, n = re.subn(pattern, repl, out, flags=re.IGNORECASE)
        total += n
    return {"redacted_text": out, "redaction_count": total}


def classify_risk_tier(domain: str, text: str) -> dict:
    low = text.lower()
    matched = [t for t in TRIGGERS if t in low]
    tier = "CRITICAL_ESCALATION" if matched else "STANDARD_REVIEW"
    return {"domain": domain, "tier": tier, "matched_triggers": matched}


def issue_hitl_receipt(record_id: str, action: str, reviewer_id: str = "", token: str = "") -> dict:
    if not reviewer_id.strip() or not token.strip().startswith("ENT-APPROVE-") or len(token.strip()) < 15:
        return {
            "status": "BLOCKED_HITL_REQUIRED",
            "record_id": record_id,
            "action": action,
            "audit_receipt": None,
        }
    payload = f"{record_id}|{action}|{reviewer_id.strip()}|{token.strip()}"
    receipt = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16].upper()
    return {
        "status": "APPROVED_BY_HITL",
        "record_id": record_id,
        "action": action,
        "reviewer_id": reviewer_id.strip(),
        "audit_receipt": receipt,
    }
