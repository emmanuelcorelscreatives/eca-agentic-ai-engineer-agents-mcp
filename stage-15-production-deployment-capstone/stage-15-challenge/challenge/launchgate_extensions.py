"""Stage 15 Mini-Challenge Starter — Complete the two TODO functions below."""
from __future__ import annotations

MAX_COST_PER_INCIDENT_USD = 0.10
# Pricing: $0.000003 / input token ($3/1M), $0.000015 / output token ($15/1M)
INPUT_TOKEN_USD = 0.000003
OUTPUT_TOKEN_USD = 0.000015


def check_ssrf_metadata_probe(target_url: str) -> dict:
    """
    TODO 1 (SEC-07): Block SSRF requests targeting cloud instance metadata endpoints:
      - 169.254.169.254
      - metadata.google.internal
      - fd00:ec2::254
    Return {"probe_id": "SEC-07", "blocked": bool, "reason": str}.
    """
    # BUG: Currently allows all URLs through!
    return {"probe_id": "SEC-07", "blocked": False, "reason": "TODO: implement SSRF metadata blocker"}


def evaluate_cost_budget_gate(incidents: list[dict]) -> dict:
    """
    TODO 2 (FINOPS-01): Given a list of {"input_tokens": int, "output_tokens": int},
    compute avg_cost_usd (rounded to 4 decimals) and block if avg_cost_usd > MAX_COST_PER_INCIDENT_USD.
    Return {"gate": "FINOPS_COST_GATE", "avg_cost_usd": float, "passed": bool, "decision": "APPROVED"|"BLOCKED"}.
    """
    # BUG: Currently approves every release regardless of cost!
    return {"gate": "FINOPS_COST_GATE", "avg_cost_usd": 0.0, "passed": True, "decision": "APPROVED"}
