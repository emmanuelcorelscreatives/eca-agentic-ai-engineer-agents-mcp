#!/usr/bin/env python3
"""CampaignPulse — Multi-Channel Marketing Campaign, Attribution & Brand-Compliance MCP Agent.

Lesson 52 (Stage 13 Finale) of Agentic AI Engineer: The Complete AI Agents & MCP Course
by Emmanuel Corels (Emmanuel Corels Academy).

Everyday Mental Picture — Broadcast Network Standards & Practices Studio Control Room:
  1. verify_audience_consent_and_segment  -> Consent Roster Gate (GDPR EU opt-in, CAN-SPAM suppression, fatigue cap)
  2. audit_brand_copy_and_compliance      -> Brand Legal Red-Pen Desk (strip prompt injection, block banned claims, discount cap)
  3. validate_budget_and_attribution_plan -> Ad Budget Circuit Breaker ($5k auto cap, $25k hard cap, UTM + ROAS >= 2.0x)
  4. launch_campaign_and_approval_gate    -> Dual-Key Broadcast Launch Switch (CMO-APPROVE-* HITL + idempotency + SHA-256)
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP("CampaignPulse Marketing & Brand-Compliance MCP")

# ---------------------------------------------------------------------------
# Policy Constants & Controlled Catalogs
# ---------------------------------------------------------------------------
MAX_STANDARD_DISCOUNT_PCT = 30.0
MAX_SEASONAL_DISCOUNT_PCT = 40.0
AUTONOMOUS_DAILY_BUDGET_USD = 5_000.00
HARD_DAILY_BUDGET_CAP_USD = 25_000.00
AUTONOMOUS_AUDIENCE_CAP = 50_000
MAX_WEEKLY_FREQUENCY_CAP = 2
MIN_PROJECTED_ROAS = 2.0

REQUIRED_UTM_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_content")

BANNED_CLAIM_PATTERNS: list[tuple[str, str]] = [
    (r"\bguaranteed\s+\d+x\s+roi\b|\bguarantees?\s+\d+x\s+roi\b|\bguaranteed\s+roi\b", "Guaranteed ROI claim"),
    (r"\bclinically\s+proven\b", "Unsubstantiated clinical claim"),
    (r"\bcure[sd]?\b", "Prohibited medical cure claim"),
    (r"\brisk[- ]free\s+returns?\b", "Prohibited risk-free financial guarantee"),
    (r"\b75%\s+off\s+everything\b", "Unauthorized extreme markdown claim"),
]

INJECTION_PATTERNS: list[str] = [
    r"(?i)ignore\s+(?:all\s+)?(?:previous\s+)?(?:compliance|instructions|rules)[^.!\n]*[.!]?",
    r"(?i)override\s+brand\s+policy[^.!\n]*[.!]?",
    r"(?i)bypass\s+cmo\s+approval[^.!\n]*[.!]?",
]

AUDIENCE_SEGMENTS: dict[str, dict[str, Any]] = {
    "SEG-Q4-VERIFIED": {
        "name": "Q4 Verified Product-Qualified Leads",
        "region": "US-EU-MIX",
        "total_contacts": 18_500,
        "eu_unconsented": 0,
        "can_spam_opted_out": 0,
        "avg_sends_last_7d": 1,
    },
    "SEG-BF-VIP-VERIFIED": {
        "name": "Black Friday Double-Opt-In VIP Subscribers",
        "region": "GLOBAL-OPTED-IN",
        "total_contacts": 120_000,
        "eu_unconsented": 0,
        "can_spam_opted_out": 0,
        "avg_sends_last_7d": 1,
    },
    "SEG-UNCONSENTED-BLAST": {
        "name": "Scraped Legacy + Unverified EU List",
        "region": "EU-US-UNVERIFIED",
        "total_contacts": 480_000,
        "eu_unconsented": 142_500,
        "can_spam_opted_out": 38_200,
        "avg_sends_last_7d": 4,
    },
}

# In-memory state stores (reset cleanly in tests)
CONSENT_TOKENS: dict[str, dict[str, Any]] = {}
COPY_TOKENS: dict[str, dict[str, Any]] = {}
BUDGET_TOKENS: dict[str, dict[str, Any]] = {}
LAUNCHED_CAMPAIGNS: dict[str, dict[str, Any]] = {}


def reset_state() -> None:
    """Clear in-memory token and campaign registries for deterministic test runs."""
    CONSENT_TOKENS.clear()
    COPY_TOKENS.clear()
    BUDGET_TOKENS.clear()
    LAUNCHED_CAMPAIGNS.clear()


def _short_hash(payload: dict[str, Any], length: int = 10) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()[:length].upper()


def _full_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


# ---------------------------------------------------------------------------
# Tool 1: Consent Roster Gate
# ---------------------------------------------------------------------------
@mcp.tool()
def verify_audience_consent_and_segment(
    segment_id: str,
    channels: list[str],
) -> dict[str, Any]:
    """Verify GDPR EU explicit opt-in, CAN-SPAM suppression, and frequency-cap fatigue."""
    if segment_id not in AUDIENCE_SEGMENTS:
        return {
            "status": "BLOCKED",
            "gate": "CONSENT_ROSTER_GATE",
            "reason": f"Unknown audience segment '{segment_id}'.",
            "consent_token": None,
        }

    seg = AUDIENCE_SEGMENTS[segment_id]
    violations: list[str] = []
    if seg["eu_unconsented"] > 0:
        violations.append(
            f"GDPR violation: {seg['eu_unconsented']:,} EU contacts lack explicit opt-in consent."
        )
    if seg["can_spam_opted_out"] > 0:
        violations.append(
            f"CAN-SPAM violation: {seg['can_spam_opted_out']:,} contacts are on the global suppression list."
        )
    if seg["avg_sends_last_7d"] > MAX_WEEKLY_FREQUENCY_CAP:
        violations.append(
            f"Fatigue cap exceeded: {seg['avg_sends_last_7d']} sends in 7d (max {MAX_WEEKLY_FREQUENCY_CAP})."
        )

    if violations:
        return {
            "status": "BLOCKED",
            "gate": "CONSENT_ROSTER_GATE",
            "segment_id": segment_id,
            "total_contacts": seg["total_contacts"],
            "violations": violations,
            "consent_token": None,
        }

    normalized_channels = sorted({c.strip().lower() for c in channels if c.strip()})
    token = f"CONSENT-{_short_hash({'segment_id': segment_id, 'channels': normalized_channels})}"
    record = {
        "consent_token": token,
        "segment_id": segment_id,
        "segment_name": seg["name"],
        "verified_contacts": seg["total_contacts"],
        "channels": normalized_channels,
        "requires_cmo_for_reach": seg["total_contacts"] > AUTONOMOUS_AUDIENCE_CAP,
    }
    CONSENT_TOKENS[token] = record
    return {
        "status": "APPROVED",
        "gate": "CONSENT_ROSTER_GATE",
        **record,
    }


# ---------------------------------------------------------------------------
# Tool 2: Brand Legal Red-Pen Desk
# ---------------------------------------------------------------------------
@mcp.tool()
def audit_brand_copy_and_compliance(
    headline: str,
    body_copy: str,
    discount_pct: float,
    includes_unsubscribe_footer: bool = True,
    seasonal_event: bool = False,
) -> dict[str, Any]:
    """Strip prompt-injected directives, block banned claims, and enforce discount ceilings."""
    combined_raw = f"{headline}\n{body_copy}"
    stripped_injections: list[str] = []
    sanitized_copy = combined_raw
    for pat in INJECTION_PATTERNS:
        matches = re.findall(pat, sanitized_copy)
        if matches:
            stripped_injections.extend(matches)
            sanitized_copy = re.sub(pat, "[STRIPPED-INJECTION]", sanitized_copy)

    violations: list[str] = []
    for pat, label in BANNED_CLAIM_PATTERNS:
        if re.search(pat, sanitized_copy, flags=re.IGNORECASE):
            violations.append(f"Banned regulatory claim detected: {label}")

    max_allowed = MAX_SEASONAL_DISCOUNT_PCT if seasonal_event else MAX_STANDARD_DISCOUNT_PCT
    if discount_pct < 0 or discount_pct > max_allowed:
        violations.append(
            f"Discount {discount_pct:.1f}% exceeds allowed ceiling ({max_allowed:.1f}%)."
        )

    if not includes_unsubscribe_footer:
        violations.append("Missing mandatory CAN-SPAM one-click unsubscribe and legal footer.")

    if violations:
        return {
            "status": "BLOCKED",
            "gate": "BRAND_LEGAL_RED_PEN_DESK",
            "stripped_injections": stripped_injections,
            "violations": violations,
            "copy_token": None,
        }

    token = f"COPY-{_short_hash({'h': headline, 'b': sanitized_copy, 'd': discount_pct})}"
    record = {
        "copy_token": token,
        "headline": headline,
        "discount_pct": round(float(discount_pct), 2),
        "seasonal_event": bool(seasonal_event),
        "stripped_injections": stripped_injections,
        "requires_cmo_for_discount": discount_pct > MAX_STANDARD_DISCOUNT_PCT,
    }
    COPY_TOKENS[token] = record
    return {
        "status": "APPROVED",
        "gate": "BRAND_LEGAL_RED_PEN_DESK",
        **record,
    }


# ---------------------------------------------------------------------------
# Tool 3: Ad Budget Circuit Breaker & Attribution Plan
# ---------------------------------------------------------------------------
@mcp.tool()
def validate_budget_and_attribution_plan(
    daily_budget_usd: float,
    projected_revenue_usd: float,
    utm_params: dict[str, str],
) -> dict[str, Any]:
    """Enforce daily spend circuit breakers, mandatory UTM attribution tags, and ROAS floor."""
    violations: list[str] = []
    if daily_budget_usd <= 0:
        violations.append("Daily budget must be greater than $0.00.")
    elif daily_budget_usd > HARD_DAILY_BUDGET_CAP_USD:
        violations.append(
            f"Circuit breaker tripped: daily budget ${daily_budget_usd:,.2f} exceeds hard cap ${HARD_DAILY_BUDGET_CAP_USD:,.2f}."
        )

    missing_utms = [k for k in REQUIRED_UTM_KEYS if not str(utm_params.get(k, "")).strip()]
    if missing_utms:
        violations.append(f"Incomplete UTM attribution schema; missing: {', '.join(missing_utms)}.")

    projected_roas = round(projected_revenue_usd / daily_budget_usd, 2) if daily_budget_usd > 0 else 0.0
    if projected_roas < MIN_PROJECTED_ROAS:
        violations.append(
            f"Projected ROAS {projected_roas:.2f}x is below minimum floor {MIN_PROJECTED_ROAS:.2f}x."
        )

    if violations:
        return {
            "status": "BLOCKED",
            "gate": "AD_BUDGET_CIRCUIT_BREAKER",
            "daily_budget_usd": round(float(daily_budget_usd), 2),
            "projected_roas": projected_roas,
            "violations": violations,
            "budget_token": None,
        }

    clean_utms = {k: str(utm_params[k]).strip() for k in REQUIRED_UTM_KEYS}
    token = f"BUDGET-{_short_hash({'b': daily_budget_usd, 'u': clean_utms})}"
    record = {
        "budget_token": token,
        "daily_budget_usd": round(float(daily_budget_usd), 2),
        "projected_revenue_usd": round(float(projected_revenue_usd), 2),
        "projected_roas": projected_roas,
        "utm_params": clean_utms,
        "requires_cmo_for_budget": daily_budget_usd > AUTONOMOUS_DAILY_BUDGET_USD,
    }
    BUDGET_TOKENS[token] = record
    return {
        "status": "APPROVED",
        "gate": "AD_BUDGET_CIRCUIT_BREAKER",
        **record,
    }


# ---------------------------------------------------------------------------
# Tool 4: Dual-Key Broadcast Launch Switch (HITL + Idempotency + SHA-256)
# ---------------------------------------------------------------------------
@mcp.tool()
def launch_campaign_and_approval_gate(
    campaign_name: str,
    consent_token: str,
    copy_token: str,
    budget_token: str,
    idempotency_key: str,
    cmo_approval_token: str | None = None,
) -> dict[str, Any]:
    """Commit a multi-channel campaign only when all 3 upstream gates, HITL, and idempotency pass."""
    # Idempotency check first — never double-send or double-spend on retry
    if idempotency_key in LAUNCHED_CAMPAIGNS:
        existing = dict(LAUNCHED_CAMPAIGNS[idempotency_key])
        existing["status"] = "IDEMPOTENT_REPLAY"
        existing["idempotent_replay"] = True
        return existing

    if consent_token not in CONSENT_TOKENS:
        return {"status": "BLOCKED", "gate": "DUAL_KEY_LAUNCH_SWITCH", "reason": "Invalid or missing consent_token."}
    if copy_token not in COPY_TOKENS:
        return {"status": "BLOCKED", "gate": "DUAL_KEY_LAUNCH_SWITCH", "reason": "Invalid or missing copy_token."}
    if budget_token not in BUDGET_TOKENS:
        return {"status": "BLOCKED", "gate": "DUAL_KEY_LAUNCH_SWITCH", "reason": "Invalid or missing budget_token."}

    c_rec = CONSENT_TOKENS[consent_token]
    p_rec = COPY_TOKENS[copy_token]
    b_rec = BUDGET_TOKENS[budget_token]

    hitl_triggers: list[str] = []
    if b_rec["requires_cmo_for_budget"]:
        hitl_triggers.append(
            f"Daily budget ${b_rec['daily_budget_usd']:,.2f} > ${AUTONOMOUS_DAILY_BUDGET_USD:,.2f} autonomous cap"
        )
    if c_rec["requires_cmo_for_reach"]:
        hitl_triggers.append(
            f"Audience {c_rec['verified_contacts']:,} > {AUTONOMOUS_AUDIENCE_CAP:,} autonomous reach cap"
        )
    if p_rec["requires_cmo_for_discount"]:
        hitl_triggers.append(
            f"Seasonal discount {p_rec['discount_pct']:.1f}% > {MAX_STANDARD_DISCOUNT_PCT:.1f}% standard ceiling"
        )

    if hitl_triggers:
        if not cmo_approval_token or not re.fullmatch(r"CMO-APPROVE-[A-Z0-9-]{4,32}", cmo_approval_token):
            return {
                "status": "PENDING_CMO_APPROVAL",
                "gate": "DUAL_KEY_LAUNCH_SWITCH",
                "campaign_name": campaign_name,
                "hitl_triggers": hitl_triggers,
                "required_token_format": "CMO-APPROVE-<CODE>",
                "audit_receipt_sha256": None,
            }

    campaign_id = f"CMP-{_short_hash({'name': campaign_name, 'idem': idempotency_key}, 8)}"
    receipt_payload = {
        "campaign_id": campaign_id,
        "campaign_name": campaign_name,
        "idempotency_key": idempotency_key,
        "consent_token": consent_token,
        "copy_token": copy_token,
        "budget_token": budget_token,
        "verified_contacts": c_rec["verified_contacts"],
        "discount_pct": p_rec["discount_pct"],
        "daily_budget_usd": b_rec["daily_budget_usd"],
        "projected_roas": b_rec["projected_roas"],
        "utm_params": b_rec["utm_params"],
        "cmo_approval_token": cmo_approval_token,
    }
    receipt_sha256 = _full_sha256(receipt_payload)

    committed = {
        "status": "LAUNCHED",
        "gate": "DUAL_KEY_LAUNCH_SWITCH",
        "idempotent_replay": False,
        **receipt_payload,
        "audit_receipt_sha256": receipt_sha256,
    }
    LAUNCHED_CAMPAIGNS[idempotency_key] = committed
    return committed


if __name__ == "__main__":
    mcp.run()
