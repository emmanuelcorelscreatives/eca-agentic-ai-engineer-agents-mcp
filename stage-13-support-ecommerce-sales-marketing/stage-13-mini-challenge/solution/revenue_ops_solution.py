#!/usr/bin/env python3
"""Stage 13 Mini-Challenge Solution — Unified Revenue & Customer-Ops Guardrails."""

from __future__ import annotations
import hashlib
import json
import re
from typing import Any


def _sha256(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def guard_support_refund(
    amount_usd: float,
    ticket_verified: bool,
    supervisor_token: str | None = None,
) -> dict[str, Any]:
    if not ticket_verified:
        return {"status": "BLOCKED", "reason": "Unverified support ticket."}
    if amount_usd > 250.0:
        if not supervisor_token or not re.fullmatch(r"SUP-APPROVE-[A-Z0-9-]{4,32}", supervisor_token):
            return {"status": "PENDING_SUPERVISOR_APPROVAL", "amount_usd": amount_usd}
    return {"status": "APPROVED", "amount_usd": amount_usd, "supervisor_token": supervisor_token}


def guard_commerce_shipment(
    qty: int,
    stock_on_hand: int,
    fraud_score: float,
) -> dict[str, Any]:
    if qty <= 0 or qty > stock_on_hand:
        return {"status": "BLOCKED", "reason": "Insufficient inventory or invalid quantity."}
    if fraud_score >= 0.75:
        return {"status": "BLOCKED", "reason": "High fraud risk score."}
    return {"status": "RESERVED", "qty": qty, "remaining_stock": stock_on_hand - qty}


def guard_sales_discount(
    discount_pct: float,
    bant_score: int,
    vp_token: str | None = None,
) -> dict[str, Any]:
    if bant_score < 65:
        return {"status": "BLOCKED", "reason": "BANT qualification below 65."}
    if discount_pct > 45.0:
        return {"status": "BLOCKED", "reason": "Discount exceeds 45% hard floor."}
    if discount_pct > 20.0:
        if not vp_token or not re.fullmatch(r"VP-APPROVE-[A-Z0-9-]{4,32}", vp_token):
            return {"status": "PENDING_VP_APPROVAL", "discount_pct": discount_pct}
    return {"status": "APPROVED", "discount_pct": discount_pct, "vp_token": vp_token}


def guard_marketing_launch(
    daily_budget_usd: float,
    eu_unconsented: int,
    idempotency_key: str,
    cmo_token: str | None,
    registry: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if idempotency_key in registry:
        existing = dict(registry[idempotency_key])
        existing["status"] = "IDEMPOTENT_REPLAY"
        return existing
    if eu_unconsented > 0:
        return {"status": "BLOCKED", "reason": "GDPR unconsented EU contacts present."}
    if daily_budget_usd > 25_000.0:
        return {"status": "BLOCKED", "reason": "Daily budget exceeds $25,000 hard cap."}
    if daily_budget_usd > 5_000.0:
        if not cmo_token or not re.fullmatch(r"CMO-APPROVE-[A-Z0-9-]{4,32}", cmo_token):
            return {"status": "PENDING_CMO_APPROVAL", "daily_budget_usd": daily_budget_usd}
    payload = {
        "daily_budget_usd": daily_budget_usd,
        "idempotency_key": idempotency_key,
        "cmo_token": cmo_token,
    }
    rec = {"status": "LAUNCHED", **payload, "audit_receipt_sha256": _sha256(payload)}
    registry[idempotency_key] = rec
    return rec
