"""Pattern 1: Semantic / Intent Router with Confidence Scoring & Fallback Escalation."""

from __future__ import annotations

from dataclasses import dataclass, asdict
import re
import time


@dataclass
class RouteDecision:
    query: str
    route: str
    confidence: float
    escalated: bool
    matched_signals: list[str]
    specialist_agent: str
    response: str
    estimated_tokens: int
    latency_ms: float

    def to_dict(self) -> dict:
        return asdict(self)


ROUTE_RULES: dict[str, dict] = {
    "security": {
        "agent": "SecurityIncidentAgent",
        "tokens": 310,
        "keywords": {
            "breach": 0.42,
            "cve": 0.40,
            "unauthorized": 0.36,
            "token": 0.25,
            "leaked": 0.38,
            "firewall": 0.34,
            "phishing": 0.38,
            "intrusion": 0.40,
            "vulnerability": 0.36,
            "secret": 0.28,
        },
        "handler": lambda q: (
            "SecurityIncidentAgent isolated the affected credential scope, "
            "triggered automatic key rotation, and opened a P1 audit trail."
        ),
    },
    "billing": {
        "agent": "BillingOperationsAgent",
        "tokens": 240,
        "keywords": {
            "invoice": 0.40,
            "refund": 0.42,
            "charge": 0.34,
            "subscription": 0.36,
            "prorated": 0.38,
            "payment": 0.34,
            "credit": 0.30,
            "seat": 0.26,
            "overbilled": 0.42,
            "receipt": 0.32,
        },
        "handler": lambda q: (
            "BillingOperationsAgent verified the ledger entry, calculated the "
            "prorated adjustment, and queued an automated credit memo."
        ),
    },
    "devops": {
        "agent": "DevOpsReliabilityAgent",
        "tokens": 290,
        "keywords": {
            "kubernetes": 0.40,
            "pod": 0.34,
            "deploy": 0.34,
            "latency": 0.32,
            "crashloopbackoff": 0.44,
            "pipeline": 0.36,
            "rollback": 0.38,
            "docker": 0.34,
            "terraform": 0.38,
            "cluster": 0.32,
        },
        "handler": lambda q: (
            "DevOpsReliabilityAgent inspected cluster health, pinned the last "
            "green revision, and prepared a staged canary rollback."
        ),
    },
}

CONFIDENCE_THRESHOLD = 0.60


def route_request(query: str, threshold: float = CONFIDENCE_THRESHOLD) -> RouteDecision:
    """Classify an incoming request and dispatch it to one focused specialist agent."""
    t0 = time.perf_counter()
    tokens = set(re.findall(r"[a-z0-9]+", query.lower()))

    best_route = "general"
    best_score = 0.0
    best_signals: list[str] = []

    for route_name, cfg in ROUTE_RULES.items():
        matched = [kw for kw in cfg["keywords"] if kw in tokens]
        raw_score = sum(cfg["keywords"][kw] for kw in matched)
        # Normalize cleanly into [0.0, 0.99]
        score = round(min(0.99, raw_score), 2)
        if score > best_score:
            best_score = score
            best_route = route_name
            best_signals = sorted(matched)

    if best_score < threshold:
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        return RouteDecision(
            query=query,
            route="general",
            confidence=round(max(0.25, best_score), 2),
            escalated=True,
            matched_signals=best_signals,
            specialist_agent="GeneralTriageAgent",
            response=(
                "Confidence below threshold — escalated to GeneralTriageAgent "
                "for clarifying questions before invoking specialized tools."
            ),
            estimated_tokens=180,
            latency_ms=elapsed,
        )

    cfg = ROUTE_RULES[best_route]
    elapsed = round((time.perf_counter() - t0) * 1000, 2)
    return RouteDecision(
        query=query,
        route=best_route,
        confidence=best_score,
        escalated=False,
        matched_signals=best_signals,
        specialist_agent=cfg["agent"],
        response=cfg["handler"](query),
        estimated_tokens=cfg["tokens"],
        latency_ms=elapsed,
    )
