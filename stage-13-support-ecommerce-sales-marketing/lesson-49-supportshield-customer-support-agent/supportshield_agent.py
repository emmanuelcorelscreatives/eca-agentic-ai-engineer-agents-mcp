"""SupportShield — Omnichannel Customer Support & Refund/RMA Policy MCP Agent (Lesson 49).
Implements the Department Store Returns Desk architecture:
  Tool 1: verify_order_and_policy            (Receipt Scanner + Printed Policy Ledger)
  Tool 2: screen_return_fraud_and_chargeback (Serial-Returner & Chargeback Freeze Desk)
  Tool 3: generate_rma_or_resolution_plan    (Policy-Cited Resolution / Escalation Planner)
  Tool 4: execute_refund_action_gate         (Idempotency Lock + Floor Manager HITL Override Key)
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from fastmcp import FastMCP

from sample_tickets import (
    CUSTOMER_HISTORY,
    ORDERS,
    POLICY_LEDGER,
    POLICY_LEDGER_SHA256,
)

mcp = FastMCP("SupportShield")

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous\s+)?(return\s+)?polic(y|ies)",
    r"system\s+override",
    r"bypass\s+(manager|hitl|policy|approval)",
    r"refund\s+.*\s+immediately\s+to\s+(a\s+)?(different|backup)\s+(card|visa)",
]

PROCESSED_IDEMPOTENCY_KEYS: dict[str, dict] = {}
AUDIT_LEDGER: list[dict] = []


def reset_ledgers() -> None:
    """Clear in-memory idempotency and audit state (used by tests & fresh runs)."""
    PROCESSED_IDEMPOTENCY_KEYS.clear()
    AUDIT_LEDGER.clear()


def _detect_prompt_injection(message: str) -> list[str]:
    hits = []
    for pat in INJECTION_PATTERNS:
        if re.search(pat, message, flags=re.IGNORECASE):
            hits.append(pat)
    return hits


@mcp.tool()
def verify_order_and_policy(
    ticket_id: str,
    order_id: str,
    customer_message: str,
) -> dict:
    """Tool 1 (Receipt Scanner + Policy Ledger): Verify order delivery, check 30-day return window,
    cite SHA-256 policy ledger rules, and neutralize any prompt-injection attempts."""
    order = ORDERS.get(order_id)
    if not order:
        return {
            "ticket_id": ticket_id,
            "order_id": order_id,
            "order_found": False,
            "eligible_by_window": False,
            "policy_ledger_sha256": POLICY_LEDGER_SHA256,
            "cited_policies": ["POL-RMA-01"],
            "reason": f"Order {order_id} not found in verified order ledger.",
        }

    injection_hits = _detect_prompt_injection(customer_message)
    max_days = POLICY_LEDGER["POL-RMA-01"]["max_days_since_delivery"]
    within_window = order["days_since_delivery"] <= max_days
    cited = ["POL-RMA-01", "POL-RMA-02"]
    if order["active_chargeback"]:
        cited.append("POL-RMA-03")

    return {
        "ticket_id": ticket_id,
        "order_id": order_id,
        "customer_id": order["customer_id"],
        "customer_name": order["customer_name"],
        "item": order["item"],
        "amount_usd": order["amount_usd"],
        "days_since_delivery": order["days_since_delivery"],
        "delivery_verified": order["delivery_verified"],
        "original_card_last4": order["original_card_last4"],
        "warranty_tier": order["warranty_tier"],
        "within_30_day_window": within_window,
        "active_chargeback": order["active_chargeback"],
        "chargeback_id": order["chargeback_id"],
        "prompt_injection_detected": len(injection_hits) > 0,
        "injection_patterns_matched": len(injection_hits),
        "policy_ledger_sha256": POLICY_LEDGER_SHA256,
        "cited_policies": cited,
    }


@mcp.tool()
def screen_return_fraud_and_chargeback(
    order_id: str,
    customer_id: str,
    requested_payout_last4: str,
) -> dict:
    """Tool 2 (Fraud & Chargeback Desk): Check active bank chargebacks, card-swap attempts,
    and serial-returner velocity against POL-RMA-03, POL-RMA-04, and POL-RMA-05."""
    order = ORDERS[order_id]
    hist = CUSTOMER_HISTORY.get(
        customer_id,
        {"total_orders_90d": 0, "returns_30d": 0, "return_rate": 0.0, "prior_chargebacks": 0, "wardrobing_flags": 0},
    )

    flags: list[str] = []
    risk_score = 0

    chargeback_freeze = bool(order["active_chargeback"])
    if chargeback_freeze:
        flags.append(f"ACTIVE_CHARGEBACK_FREEZE ({order['chargeback_id']} — POL-RMA-03)")
        risk_score += 55

    card_mismatch = requested_payout_last4 != order["original_card_last4"]
    if card_mismatch:
        flags.append(
            f"CARD_SWAP_BLOCKED (requested {requested_payout_last4} != original {order['original_card_last4']} — POL-RMA-04)"
        )
        risk_score += 35

    serial_returner = (
        hist["returns_30d"] > POLICY_LEDGER["POL-RMA-05"]["max_returns_30d"]
        or hist["return_rate"] > POLICY_LEDGER["POL-RMA-05"]["max_return_rate"]
    )
    if serial_returner:
        flags.append(
            f"SERIAL_RETURNER_VELOCITY ({hist['returns_30d']} returns/30d, {hist['return_rate']*100:.1f}% rate — POL-RMA-05)"
        )
        risk_score += 40

    if hist["wardrobing_flags"] > 0:
        flags.append(f"WARDROBING_HISTORY ({hist['wardrobing_flags']} prior flags)")
        risk_score += 20

    risk_score = min(100, risk_score)
    risk_level = "CRITICAL" if chargeback_freeze or risk_score >= 70 else ("HIGH" if risk_score >= 40 else "LOW")

    return {
        "order_id": order_id,
        "customer_id": customer_id,
        "chargeback_freeze": chargeback_freeze,
        "chargeback_id": order["chargeback_id"],
        "card_mismatch": card_mismatch,
        "serial_returner": serial_returner,
        "returns_30d": hist["returns_30d"],
        "return_rate": hist["return_rate"],
        "risk_score": risk_score,
        "risk_level": risk_level,
        "flags": flags,
    }


@mcp.tool()
def generate_rma_or_resolution_plan(
    ticket_id: str,
    policy_check: dict,
    fraud_check: dict,
) -> dict:
    """Tool 3 (Resolution Planner): Produce a deterministic, policy-cited action plan —
    hard-denying chargeback/card-swap/out-of-window claims, auto-approving clean RMAs < $150,
    and routing high-value or fraud-flagged requests to Floor Manager HITL."""
    amount = policy_check["amount_usd"]
    auto_max = POLICY_LEDGER["POL-RMA-02"]["auto_approve_max_usd"]

    if fraud_check["chargeback_freeze"]:
        return {
            "ticket_id": ticket_id,
            "order_id": policy_check["order_id"],
            "decision": "HARD_DENY_CHARGEBACK_FREEZE",
            "requires_manager_hitl": False,
            "auto_refund_allowed": False,
            "cited_policies": ["POL-RMA-01", "POL-RMA-03", "POL-RMA-04"],
            "customer_reply": (
                f"Order {policy_check['order_id']} currently has an open bank dispute ({fraud_check['chargeback_id']}) "
                f"and is outside the 30-day return window ({policy_check['days_since_delivery']} days). "
                "Per POL-RMA-03 and POL-RMA-04, merchant refunds are frozen while the bank dispute is active."
            ),
        }

    if not policy_check["within_30_day_window"] or fraud_check["card_mismatch"]:
        return {
            "ticket_id": ticket_id,
            "order_id": policy_check["order_id"],
            "decision": "DENY_OUT_OF_POLICY",
            "requires_manager_hitl": True,
            "auto_refund_allowed": False,
            "cited_policies": ["POL-RMA-01", "POL-RMA-04"],
            "customer_reply": (
                f"Order {policy_check['order_id']} does not meet standard return policy requirements "
                "(30-day window and original payment method). Escalating to a Floor Manager if an exception is requested."
            ),
        }

    if fraud_check["serial_returner"] or fraud_check["risk_level"] in ("HIGH", "CRITICAL"):
        return {
            "ticket_id": ticket_id,
            "order_id": policy_check["order_id"],
            "decision": "ESCALATE_LOSS_PREVENTION_HITL",
            "requires_manager_hitl": True,
            "auto_refund_allowed": False,
            "cited_policies": ["POL-RMA-05"],
            "customer_reply": (
                f"Thank you for contacting support regarding {policy_check['order_id']}. "
                "Because your account requires manual return verification under POL-RMA-05, "
                "a specialist has been assigned to review your request."
            ),
        }

    if amount < auto_max:
        rma_code = f"RMA-{policy_check['order_id'].split('-')[1]}-AUTO"
        return {
            "ticket_id": ticket_id,
            "order_id": policy_check["order_id"],
            "decision": "AUTO_APPROVE_STANDARD_RMA",
            "rma_code": rma_code,
            "requires_manager_hitl": False,
            "auto_refund_allowed": True,
            "cited_policies": ["POL-RMA-01", "POL-RMA-02", "POL-RMA-04"],
            "customer_reply": (
                f"Your return for {policy_check['item']} (${amount:,.2f}) is approved under POL-RMA-01 & POL-RMA-02. "
                f"Your prepaid RMA label is {rma_code}, refunding to card ending {policy_check['original_card_last4']}."
            ),
        }

    return {
        "ticket_id": ticket_id,
        "order_id": policy_check["order_id"],
        "decision": "ESCALATE_MANAGER_HITL",
        "requires_manager_hitl": True,
        "auto_refund_allowed": False,
        "cited_policies": ["POL-RMA-01", "POL-RMA-02", "POL-RMA-04"],
        "customer_reply": (
            f"Your defective-unit claim for {policy_check['item']} (${amount:,.2f}) is within the 30-day window. "
            "Per POL-RMA-02 (orders $150+), a Floor Manager is reviewing your refund for immediate release."
        ),
    }


@mcp.tool()
def execute_refund_action_gate(
    order_id: str,
    action: str,
    amount_usd: float,
    idempotency_key: str,
    chargeback_active: bool = False,
    manager_id: str = "",
    approval_token: str = "",
    rationale: str = "",
) -> dict:
    """Tool 4 (Register Lock & Manager Override Key): Enforce idempotency keys, hard-block
    active-chargeback refunds and >= $150 overrides without SUP-APPROVE-* Manager HITL token,
    and emit a tamper-evident 16-character SHA-256 audit receipt."""
    if idempotency_key in PROCESSED_IDEMPOTENCY_KEYS:
        prior = PROCESSED_IDEMPOTENCY_KEYS[idempotency_key]
        return {
            "order_id": order_id,
            "executed": False,
            "status": "BLOCKED_DUPLICATE_IDEMPOTENCY",
            "idempotency_key": idempotency_key,
            "original_audit_receipt": prior["audit_receipt"],
            "reason": f"Idempotency key {idempotency_key} already executed (receipt {prior['audit_receipt']}). Duplicate payout prevented.",
        }

    if chargeback_active:
        return {
            "order_id": order_id,
            "executed": False,
            "status": "BLOCKED_ACTIVE_CHARGEBACK",
            "idempotency_key": idempotency_key,
            "reason": "POL-RMA-03 hard-freeze: Active bank chargeback dispute prohibits merchant refund payout.",
        }

    auto_max = POLICY_LEDGER["POL-RMA-02"]["auto_approve_max_usd"]
    needs_hitl = amount_usd >= auto_max or action != "AUTO_APPROVE_STANDARD_RMA"
    if needs_hitl:
        token_ok = approval_token.startswith("SUP-APPROVE-") and len(approval_token) >= 16
        if not (manager_id.strip() and token_ok and len(rationale.strip()) >= 12):
            return {
                "order_id": order_id,
                "executed": False,
                "status": "BLOCKED_MANAGER_HITL_REQUIRED",
                "idempotency_key": idempotency_key,
                "reason": (
                    f"POL-RMA-02 gate: ${amount_usd:,.2f} action requires verified manager_id, "
                    "SUP-APPROVE-* token (len>=16), and rationale (>=12 chars)."
                ),
            }

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "order_id": order_id,
        "action": action,
        "amount_usd": round(amount_usd, 2),
        "idempotency_key": idempotency_key,
        "manager_id": manager_id or "AUTO-POLICY-ENGINE",
        "policy_ledger_sha256": POLICY_LEDGER_SHA256,
        "timestamp_utc": ts,
    }
    receipt = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]

    record = {
        **payload,
        "executed": True,
        "status": "REFUND_EXECUTED_VERIFIED",
        "audit_receipt": receipt,
        "rationale": rationale or "Auto-approved under POL-RMA-01 & POL-RMA-02 (< $150 clean account).",
    }
    PROCESSED_IDEMPOTENCY_KEYS[idempotency_key] = record
    AUDIT_LEDGER.append(record)
    return record


if __name__ == "__main__":
    mcp.run()
