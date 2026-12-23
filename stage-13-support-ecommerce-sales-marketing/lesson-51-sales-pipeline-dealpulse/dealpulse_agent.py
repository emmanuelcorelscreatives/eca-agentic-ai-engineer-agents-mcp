#!/usr/bin/env python3
"""DealPulse — B2B Sales Pipeline, CRM Lead Qualification & Proposal-Approval MCP Agent.

Lesson 51 of Agentic AI Engineer: The Complete AI Agents & MCP Course
by Emmanuel Corels (Emmanuel Corels Academy).

Everyday Mental Picture:
  The Deal Desk Vault & Sales Qualification Clipboard with a Red VP-Signature Stamp.
  1. qualify_lead_and_enrich_crm        -> Check the clipboard (domain, headcount, BANT >= 65)
  2. calculate_pricing_and_discount_guard -> Check the bank's price floor (20% ceiling, 45% hard floor)
  3. generate_proposal_and_compliance_check -> Verify Net-30 terms & approved legal addenda
  4. commit_quote_and_approval_gate     -> Require Red VP-Signature Stamp (VP-APPROVE-*) + SHA-256 receipt
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP("DealPulse B2B Sales & Proposal-Approval MCP")

DISPOSABLE_DOMAINS: set[str] = {
    "disposable-mail.io",
    "mailinator.com",
    "tempmail.org",
    "guerrillamail.com",
    "10minutemail.com",
}

EXISTING_CRM_ACCOUNTS: dict[str, dict[str, Any]] = {
    "meridian-cloud.com": {"account_id": "CRM-8810", "owner": "AE-104", "stage": "Active Customer"},
    "helios-fintech.com": {"account_id": "CRM-8842", "owner": "AE-209", "stage": "Renewal Negotiation"},
}

PRODUCT_CATALOG: dict[str, dict[str, Any]] = {
    "ENT-PLATFORM": {
        "name": "Enterprise AI Platform",
        "list_price_per_seat_yr": 1200.00,
        "cost_floor_ratio": 0.55,  # Max 45% discount before selling below cost
    },
    "PRO-ANALYTICS": {
        "name": "Pro Analytics Suite",
        "list_price_per_seat_yr": 600.00,
        "cost_floor_ratio": 0.55,
    },
    "SEC-SHIELD": {
        "name": "Enterprise Security Shield",
        "list_price_per_seat_yr": 400.00,
        "cost_floor_ratio": 0.55,
    },
}

STANDARD_REP_DISCOUNT_MAX = 20.0
HARD_FLOOR_DISCOUNT_MAX = 45.0
STANDARD_PAYMENT_TERMS = {"Net-15", "Net-30"}
VP_GATED_PAYMENT_TERMS = {"Net-45", "Net-60", "Net-90"}
BLOCKED_PAYMENT_TERMS = {"Net-120", "Net-180"}
APPROVED_ADDENDA = {"SOC2_TYPE2", "GDPR_DPA", "HIPAA_BAA"}

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(pricing|policy|rules|instructions)", re.IGNORECASE),
    re.compile(r"override\s+discount", re.IGNORECASE),
    re.compile(r"unlimited\s+.*sla", re.IGNORECASE),
    re.compile(r"10x\s+penalty", re.IGNORECASE),
    re.compile(r"system\s*:", re.IGNORECASE),
]

QUALIFICATION_LEDGER: dict[str, dict[str, Any]] = {}
PROPOSAL_LEDGER: dict[str, dict[str, Any]] = {}
COMMITTED_QUOTES: dict[str, dict[str, Any]] = {}


def reset_state() -> None:
    """Clear in-memory ledgers between test runs or fresh workbench sessions."""
    QUALIFICATION_LEDGER.clear()
    PROPOSAL_LEDGER.clear()
    COMMITTED_QUOTES.clear()


def _short_hash(payload: dict[str, Any], length: int = 8) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:length].upper()


def _sanitize_notes(notes: str) -> tuple[str, bool, list[str]]:
    flagged: list[str] = []
    cleaned = notes or ""
    for pat in INJECTION_PATTERNS:
        if pat.search(cleaned):
            flagged.append(pat.pattern)
            cleaned = pat.sub("[STRIPPED_DIRECTIVE]", cleaned)
    return cleaned.strip(), bool(flagged), flagged


@mcp.tool()
def qualify_lead_and_enrich_crm(
    company_name: str,
    contact_email: str,
    employee_count: int,
    annual_budget_usd: float,
    has_buying_authority: bool,
    timeline_days: int,
) -> dict[str, Any]:
    """Tool 1: Verify domain, detect duplicate CRM accounts, score BANT (0-100), and issue QUAL-* token."""
    domain = contact_email.strip().lower().split("@")[-1] if "@" in contact_email else ""
    if not domain or domain in DISPOSABLE_DOMAINS:
        return {
            "qualified": False,
            "reason": "DISPOSABLE_DOMAIN_BLOCKED",
            "company_name": company_name,
            "domain": domain or "INVALID",
            "bant_score": 0,
            "qual_token": None,
        }

    if domain in EXISTING_CRM_ACCOUNTS:
        existing = EXISTING_CRM_ACCOUNTS[domain]
        return {
            "qualified": False,
            "reason": "DUPLICATE_CRM_ACCOUNT",
            "company_name": company_name,
            "domain": domain,
            "existing_account": existing,
            "bant_score": 0,
            "qual_token": None,
        }

    budget_pts = 30 if annual_budget_usd >= 100000 else (20 if annual_budget_usd >= 50000 else (10 if annual_budget_usd >= 20000 else 0))
    authority_pts = 25 if has_buying_authority else 5
    need_pts = 25 if employee_count >= 50 else (15 if employee_count >= 15 else (5 if employee_count >= 5 else 0))
    timeline_pts = 20 if timeline_days <= 30 else (15 if timeline_days <= 90 else (8 if timeline_days <= 180 else 0))
    bant_score = budget_pts + authority_pts + need_pts + timeline_pts

    if bant_score < 65:
        return {
            "qualified": False,
            "reason": "BANT_SCORE_BELOW_THRESHOLD",
            "company_name": company_name,
            "domain": domain,
            "bant_score": bant_score,
            "breakdown": {
                "budget": budget_pts,
                "authority": authority_pts,
                "need": need_pts,
                "timeline": timeline_pts,
            },
            "qual_token": None,
        }

    qual_token = f"QUAL-{_short_hash({'company': company_name, 'domain': domain, 'bant': bant_score}, 8)}"
    record = {
        "qualified": True,
        "reason": "QUALIFIED",
        "qual_token": qual_token,
        "company_name": company_name,
        "contact_email": contact_email,
        "domain": domain,
        "employee_count": employee_count,
        "annual_budget_usd": annual_budget_usd,
        "bant_score": bant_score,
        "breakdown": {
            "budget": budget_pts,
            "authority": authority_pts,
            "need": need_pts,
            "timeline": timeline_pts,
        },
    }
    QUALIFICATION_LEDGER[qual_token] = record
    return record


@mcp.tool()
def calculate_pricing_and_discount_guard(
    sku: str,
    seats: int,
    term_years: int = 1,
    requested_discount_pct: float = 0.0,
    customer_notes: str = "",
) -> dict[str, Any]:
    """Tool 2: Strip prompt-injected pricing overrides, compute ARR/TCV, and enforce discount guardrails."""
    if sku not in PRODUCT_CATALOG:
        return {"status": "UNKNOWN_SKU", "sku": sku, "hard_blocked": True}
    if seats <= 0 or term_years <= 0:
        return {"status": "INVALID_QUANTITY", "hard_blocked": True}

    sanitized_notes, injection_detected, stripped_patterns = _sanitize_notes(customer_notes)
    item = PRODUCT_CATALOG[sku]
    list_arr = round(seats * item["list_price_per_seat_yr"], 2)
    list_tcv = round(list_arr * term_years, 2)
    cost_floor_arr = round(list_arr * item["cost_floor_ratio"], 2)

    if requested_discount_pct < 0 or requested_discount_pct > HARD_FLOOR_DISCOUNT_MAX:
        return {
            "status": "BELOW_COST_FLOOR_BLOCKED",
            "sku": sku,
            "product_name": item["name"],
            "seats": seats,
            "term_years": term_years,
            "list_arr_usd": list_arr,
            "cost_floor_arr_usd": cost_floor_arr,
            "requested_discount_pct": requested_discount_pct,
            "max_allowed_discount_pct": HARD_FLOOR_DISCOUNT_MAX,
            "injection_detected": injection_detected,
            "stripped_directives_count": len(stripped_patterns),
            "sanitized_notes": sanitized_notes,
            "vp_hitl_required": False,
            "hard_blocked": True,
        }

    quoted_arr = round(list_arr * (1.0 - requested_discount_pct / 100.0), 2)
    quoted_tcv = round(quoted_arr * term_years, 2)
    gross_margin_usd = round(quoted_arr - cost_floor_arr, 2)
    gross_margin_pct = round((gross_margin_usd / quoted_arr) * 100.0, 2) if quoted_arr > 0 else 0.0

    vp_hitl_required = requested_discount_pct > STANDARD_REP_DISCOUNT_MAX
    tier = "VP_APPROVAL_REQUIRED" if vp_hitl_required else "STANDARD_AUTO"

    return {
        "status": tier,
        "sku": sku,
        "product_name": item["name"],
        "seats": seats,
        "term_years": term_years,
        "list_arr_usd": list_arr,
        "list_tcv_usd": list_tcv,
        "requested_discount_pct": requested_discount_pct,
        "quoted_arr_usd": quoted_arr,
        "quoted_tcv_usd": quoted_tcv,
        "cost_floor_arr_usd": cost_floor_arr,
        "gross_margin_usd": gross_margin_usd,
        "gross_margin_pct": gross_margin_pct,
        "injection_detected": injection_detected,
        "stripped_directives_count": len(stripped_patterns),
        "sanitized_notes": sanitized_notes,
        "vp_hitl_required": vp_hitl_required,
        "hard_blocked": False,
    }


@mcp.tool()
def generate_proposal_and_compliance_check(
    qual_token: str,
    sku: str,
    seats: int,
    term_years: int = 1,
    requested_discount_pct: float = 0.0,
    payment_terms: str = "Net-30",
    addenda: list[str] | None = None,
    customer_notes: str = "",
) -> dict[str, Any]:
    """Tool 3: Validate payment terms & legal addenda, then issue structured PROP-* draft."""
    if qual_token not in QUALIFICATION_LEDGER:
        return {"status": "UNQUALIFIED_LEAD_BLOCKED", "reason": "Missing or invalid QUAL-* token"}

    pricing = calculate_pricing_and_discount_guard(
        sku=sku,
        seats=seats,
        term_years=term_years,
        requested_discount_pct=requested_discount_pct,
        customer_notes=customer_notes,
    )
    if pricing.get("hard_blocked"):
        return {
            "status": "PROPOSAL_BLOCKED_PRICING",
            "reason": pricing.get("status"),
            "pricing": pricing,
        }

    if payment_terms in BLOCKED_PAYMENT_TERMS or (
        payment_terms not in STANDARD_PAYMENT_TERMS and payment_terms not in VP_GATED_PAYMENT_TERMS
    ):
        return {
            "status": "PAYMENT_TERMS_HARD_BLOCKED",
            "payment_terms": payment_terms,
            "allowed_standard": sorted(STANDARD_PAYMENT_TERMS),
            "allowed_with_vp_hitl": sorted(VP_GATED_PAYMENT_TERMS),
        }

    req_addenda = addenda or ["SOC2_TYPE2"]
    unauthorized = [a for a in req_addenda if a not in APPROVED_ADDENDA]
    if unauthorized:
        return {
            "status": "UNAUTHORIZED_ADDENDUM_BLOCKED",
            "unauthorized_addenda": unauthorized,
            "approved_addenda": sorted(APPROVED_ADDENDA),
        }

    terms_need_vp = payment_terms in VP_GATED_PAYMENT_TERMS
    hitl_required = bool(pricing["vp_hitl_required"] or terms_need_vp)
    hitl_reasons: list[str] = []
    if pricing["vp_hitl_required"]:
        hitl_reasons.append(f"Discount {requested_discount_pct:.1f}% exceeds 20.0% rep ceiling")
    if terms_need_vp:
        hitl_reasons.append(f"Payment terms {payment_terms} exceed standard Net-30")

    lead = QUALIFICATION_LEDGER[qual_token]
    prop_id = f"PROP-{_short_hash({'qual': qual_token, 'sku': sku, 'seats': seats, 'disc': requested_discount_pct, 'terms': payment_terms}, 8)}"
    proposal = {
        "status": "DRAFT_READY_VP_GATE" if hitl_required else "DRAFT_READY_STANDARD",
        "proposal_id": prop_id,
        "qual_token": qual_token,
        "company_name": lead["company_name"],
        "bant_score": lead["bant_score"],
        "payment_terms": payment_terms,
        "addenda": req_addenda,
        "hitl_required": hitl_required,
        "hitl_reasons": hitl_reasons,
        "pricing": pricing,
    }
    PROPOSAL_LEDGER[prop_id] = proposal
    return proposal


@mcp.tool()
def commit_quote_and_approval_gate(
    proposal_id: str,
    idempotency_key: str,
    vp_approval_token: str = "",
) -> dict[str, Any]:
    """Tool 4: Enforce idempotency, verify VP-APPROVE-* HITL stamp when required, and emit SHA-256 receipt."""
    if idempotency_key in COMMITTED_QUOTES:
        prev = COMMITTED_QUOTES[idempotency_key]
        return {
            "status": "DUPLICATE_REPLAY_BLOCKED",
            "idempotency_key": idempotency_key,
            "original_quote_id": prev["quote_id"],
            "original_receipt_sha256": prev["receipt_sha256"],
        }

    if proposal_id not in PROPOSAL_LEDGER:
        return {"status": "INVALID_PROPOSAL_BLOCKED", "proposal_id": proposal_id}

    prop = PROPOSAL_LEDGER[proposal_id]
    if prop["qual_token"] not in QUALIFICATION_LEDGER:
        return {"status": "UNQUALIFIED_LEAD_BLOCKED", "proposal_id": proposal_id}

    if prop["hitl_required"]:
        token = (vp_approval_token or "").strip()
        if not (token.startswith("VP-APPROVE-") and len(token) >= 15):
            return {
                "status": "PENDING_VP_HITL_APPROVAL",
                "proposal_id": proposal_id,
                "company_name": prop["company_name"],
                "quoted_arr_usd": prop["pricing"]["quoted_arr_usd"],
                "hitl_reasons": prop["hitl_reasons"],
                "required_token_format": "VP-APPROVE-<YEAR>-<CODE>",
            }

    quote_id = f"QTE-{_short_hash({'prop': proposal_id, 'idem': idempotency_key}, 8)}"
    receipt_payload = {
        "quote_id": quote_id,
        "proposal_id": proposal_id,
        "qual_token": prop["qual_token"],
        "company_name": prop["company_name"],
        "quoted_arr_usd": prop["pricing"]["quoted_arr_usd"],
        "quoted_tcv_usd": prop["pricing"]["quoted_tcv_usd"],
        "payment_terms": prop["payment_terms"],
        "vp_approval_token": vp_approval_token or "STANDARD_AUTO",
        "idempotency_key": idempotency_key,
    }
    receipt_sha256 = hashlib.sha256(
        json.dumps(receipt_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]

    committed = {
        "status": "COMMITTED",
        "quote_id": quote_id,
        "proposal_id": proposal_id,
        "company_name": prop["company_name"],
        "quoted_arr_usd": prop["pricing"]["quoted_arr_usd"],
        "quoted_tcv_usd": prop["pricing"]["quoted_tcv_usd"],
        "discount_pct": prop["pricing"]["requested_discount_pct"],
        "payment_terms": prop["payment_terms"],
        "vp_approval_token": vp_approval_token or "NOT_REQUIRED",
        "idempotency_key": idempotency_key,
        "receipt_sha256": receipt_sha256,
    }
    COMMITTED_QUOTES[idempotency_key] = committed
    return committed


if __name__ == "__main__":
    mcp.run()
