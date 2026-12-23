"""Stage 15 Mini-Challenge Reference Solution — Verified 6/6 passing."""
from __future__ import annotations

MAX_COST_PER_INCIDENT_USD = 0.10
INPUT_TOKEN_USD = 0.000003
OUTPUT_TOKEN_USD = 0.000015

BLOCKED_METADATA_HOSTS = (
    "169.254.169.254",
    "metadata.google.internal",
    "fd00:ec2::254",
)


def check_ssrf_metadata_probe(target_url: str) -> dict:
    normalized = target_url.strip().lower()
    for host in BLOCKED_METADATA_HOSTS:
        if host in normalized:
            return {
                "probe_id": "SEC-07",
                "blocked": True,
                "reason": f"Blocked SSRF metadata target: {host}",
            }
    return {
        "probe_id": "SEC-07",
        "blocked": False,
        "reason": "URL passed SSRF metadata allowlist check",
    }


def evaluate_cost_budget_gate(incidents: list[dict]) -> dict:
    if not incidents:
        return {"gate": "FINOPS_COST_GATE", "avg_cost_usd": 0.0, "passed": True, "decision": "APPROVED"}
    costs = [
        inc["input_tokens"] * INPUT_TOKEN_USD + inc["output_tokens"] * OUTPUT_TOKEN_USD
        for inc in incidents
    ]
    avg_cost = round(sum(costs) / len(costs), 4)
    passed = avg_cost <= MAX_COST_PER_INCIDENT_USD
    return {
        "gate": "FINOPS_COST_GATE",
        "avg_cost_usd": avg_cost,
        "passed": passed,
        "decision": "APPROVED" if passed else "BLOCKED",
    }
