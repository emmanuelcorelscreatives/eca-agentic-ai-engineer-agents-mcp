"""Typed LangGraph state schema with explicit append-only state reducers."""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict


class IncidentState(TypedDict):
    """Shared state passed through every node in the incident triage graph.

    Fields annotated with operator.add are append-only reducers: each node
    returns only the new items it produced, and LangGraph merges them into
    the existing list instead of overwriting prior history.
    """

    incident_id: str
    service: str
    severity: str
    symptom: str

    # Append-only reducers (nodes return delta lists; LangGraph concatenates them)
    evidence: Annotated[list[str], operator.add]
    audit_log: Annotated[list[str], operator.add]

    # Overwrite fields (latest node update wins)
    diagnosis: str
    confidence: float
    attempts: int
    max_attempts: int
    strategy: str
    remediation_plan: str
    human_approved: bool
    status: str


def make_initial_state(
    incident_id: str = "INC-4023",
    service: str = "checkout-api",
    severity: str = "CRITICAL",
    symptom: str = "p99 latency 4820ms and 503 burst after v4.18 deploy",
    strategy: str = "safe_rollback",
    max_attempts: int = 3,
) -> IncidentState:
    """Create a clean initial IncidentState for a new LangGraph thread."""
    return {
        "incident_id": incident_id,
        "service": service,
        "severity": severity,
        "symptom": symptom,
        "evidence": [],
        "audit_log": [],
        "diagnosis": "",
        "confidence": 0.0,
        "attempts": 0,
        "max_attempts": max_attempts,
        "strategy": strategy,
        "remediation_plan": "",
        "human_approved": False,
        "status": "OPEN",
    }
