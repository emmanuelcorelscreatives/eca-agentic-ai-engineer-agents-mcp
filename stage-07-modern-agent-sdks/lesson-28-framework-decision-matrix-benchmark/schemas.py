"""Shared domain schema and deterministic tool functions for the 4-stack benchmark."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class TriageDecision(BaseModel):
    """Structured incident triage decision enforced identically across all 4 stacks."""

    incident_id: str = Field(..., description="Incident ticket ID, e.g. INC-4028")
    customer_tier: Literal["Enterprise", "Pro", "Starter"]
    root_cause: str
    refund_approved: bool
    refund_amount_usd: float = Field(..., ge=0.0)
    priority: Literal["P1", "P2", "P3"]
    policy_check_passed: bool
    recommended_action: str


INCIDENT_DB: dict[str, dict] = {
    "INC-4028": {
        "incident_id": "INC-4028",
        "customer_tier": "Enterprise",
        "reported_issue": "Duplicate Stripe invoice charge after webhook retry",
        "root_cause": "Idempotency key missing on billing webhook retry handler",
        "requested_refund_usd": 149.0,
        "priority": "P1",
    },
    "INC-4031": {
        "incident_id": "INC-4031",
        "customer_tier": "Pro",
        "reported_issue": "Inference gateway 504 timeout during batch job",
        "root_cause": "Upstream connection pool exhaustion on worker node 3",
        "requested_refund_usd": 45.0,
        "priority": "P2",
    },
    "INC-4035": {
        "incident_id": "INC-4035",
        "customer_tier": "Starter",
        "reported_issue": "Manual refund request for full annual plan",
        "root_cause": "Requested amount exceeds automated Starter tier refund ceiling",
        "requested_refund_usd": 890.0,
        "priority": "P2",
    },
}

REFUND_CAPS_USD: dict[str, float] = {
    "Enterprise": 250.0,
    "Pro": 100.0,
    "Starter": 50.0,
}


def lookup_incident_record(incident_id: str) -> dict:
    """Fetch a deterministic incident ticket from the local incident store."""
    record = INCIDENT_DB.get(incident_id.upper())
    if not record:
        return {"error": f"Unknown incident_id: {incident_id}"}
    return dict(record)


def check_refund_policy(customer_tier: str, amount_usd: float) -> dict:
    """Evaluate automated refund eligibility against tier caps."""
    cap = REFUND_CAPS_USD.get(customer_tier, 50.0)
    passed = amount_usd <= cap
    return {
        "customer_tier": customer_tier,
        "requested_refund_usd": amount_usd,
        "max_auto_refund_usd": cap,
        "policy_check_passed": passed,
        "refund_approved": passed,
        "recommended_action": (
            f"Issue automated ${amount_usd:.2f} credit and patch webhook idempotency"
            if passed
            else f"Hold ${amount_usd:.2f} refund and escalate to Finance review queue"
        ),
    }
