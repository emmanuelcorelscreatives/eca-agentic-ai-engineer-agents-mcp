#!/usr/bin/env python3
"""Shared Read-Only MCP Server (shared_kb_mcp).
Mounted by ALL agents (Triage, Investigator, Remediator) for runbooks and SLOs."""

import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("shared-kb-mcp")

RUNBOOKS = {
    "payments-gateway": {
        "runbook_id": "RB-418",
        "service": "payments-gateway",
        "severity": "SEV-1",
        "symptom_match": "worker pool deadlock / webhook latency spike",
        "safe_remediation": "restart_worker_pool",
        "target_pool": "stripe-webhook-workers",
        "fallback_rollback_version": "v2.14.3",
        "requires_approval": True,
    },
    "checkout-api": {
        "runbook_id": "RB-209",
        "service": "checkout-api",
        "severity": "SEV-2",
        "symptom_match": "redis cache stampede",
        "safe_remediation": "apply_rate_limit",
        "target_pool": "checkout-edge",
        "fallback_rollback_version": "v4.8.1",
        "requires_approval": True,
    },
}

SLOS = {
    "payments-gateway": {
        "service": "payments-gateway",
        "tier": "tier-1",
        "owner_team": "payments-sre",
        "p99_target_ms": 250,
        "error_budget_pct": 0.5,
    },
    "checkout-api": {
        "service": "checkout-api",
        "tier": "tier-1",
        "owner_team": "commerce-sre",
        "p99_target_ms": 300,
        "error_budget_pct": 1.0,
    },
}


@mcp.tool()
def search_runbooks(service: str, symptom: str) -> str:
    """Search read-only SRE runbooks for a service and symptom."""
    rb = RUNBOOKS.get(service)
    if not rb:
        return json.dumps({"status": "not_found", "service": service, "symptom": symptom})
    return json.dumps({"status": "ok", "access": "shared-read-only", "runbook": rb})


@mcp.tool()
def get_service_slo(service: str) -> str:
    """Fetch read-only SLO targets and owner metadata for a service."""
    slo = SLOS.get(service)
    if not slo:
        return json.dumps({"status": "not_found", "service": service})
    return json.dumps({"status": "ok", "access": "shared-read-only", "slo": slo})


if __name__ == "__main__":
    mcp.run(transport="stdio")
