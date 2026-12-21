#!/usr/bin/env python3
"""Ops Primitives MCP Server: Static Resources, Dynamic Templates & Prompts."""

import json
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.prompts import base

mcp = FastMCP("ops-primitives-server")

CLUSTER_CONFIG = {
    "environment": "prod-us-east-1",
    "cluster_count": 3,
    "primary_db": "pg-orders-01",
    "slo_target_pct": 99.95,
    "oncall_channel": "#ops-sev-triage",
}

RUNBOOKS = {
    "payments": {
        "owner": "payments-sre",
        "health_cmd": "curl -sf https://payments.internal/healthz",
        "steps": [
            "Check Stripe webhook queue lag on redis-pay-01.",
            "Verify pg-orders-01 connection pool < 80%.",
            "Fail over gateway pod if 5xx rate exceeds 1.5%.",
        ],
    },
    "auth": {
        "owner": "identity-sre",
        "health_cmd": "curl -sf https://auth.internal/ready",
        "steps": [
            "Inspect JWT signing key rotation status.",
            "Check Redis session cache hit ratio > 95%.",
            "Scale auth-api deployment to 6 replicas on spike.",
        ],
    },
    "search": {
        "owner": "discovery-sre",
        "health_cmd": "curl -sf https://search.internal/_cluster/health",
        "steps": [
            "Verify OpenSearch cluster status is green.",
            "Check index refresh latency under 250ms.",
            "Throttle bulk reindex jobs during peak traffic.",
        ],
    },
}


@mcp.resource(
    "config://ops/environment",
    name="ops_environment_config",
    description="Read-only production cluster configuration snapshot.",
    mime_type="application/json",
)
def get_environment_config() -> str:
    """Return the static production cluster configuration as JSON."""
    return json.dumps(CLUSTER_CONFIG, indent=2)


@mcp.resource(
    "runbook://{service}",
    name="service_runbook",
    description="Dynamic incident runbook lookup parameterized by service name.",
    mime_type="text/markdown",
)
def get_service_runbook(service: str) -> str:
    """Return the Markdown incident runbook for a known service."""
    svc = service.strip().lower()
    if svc not in RUNBOOKS:
        valid = ", ".join(sorted(RUNBOOKS))
        raise ValueError(f"Unknown service '{service}'. Valid services: {valid}")
    rb = RUNBOOKS[svc]
    steps_md = "\n".join(f"{i}. {s}" for i, s in enumerate(rb["steps"], 1))
    return (
        f"# Runbook: {svc}\n"
        f"Owner: {rb['owner']}\n"
        f"Health Check: `{rb['health_cmd']}`\n"
        f"## Triage Steps\n{steps_md}"
    )


@mcp.prompt(
    name="incident_triage_prompt",
    description="Generate structured multi-turn incident triage instructions.",
)
def incident_triage_prompt(service: str, severity: str = "sev2") -> list[base.Message]:
    """Build reusable, parameterized triage guidance referencing MCP resources."""
    svc = service.strip().lower()
    sev = severity.strip().lower()
    if svc not in RUNBOOKS:
        valid = ", ".join(sorted(RUNBOOKS))
        raise ValueError(f"Unknown service '{service}'. Valid services: {valid}")
    if sev not in ("sev1", "sev2", "sev3"):
        raise ValueError(f"Invalid severity '{severity}'. Use sev1, sev2, or sev3.")
    return [
        base.UserMessage(
            f"Triage a {sev.upper()} incident on '{svc}'. "
            f"Read config://ops/environment and runbook://{svc} before proposing actions."
        ),
        base.AssistantMessage(
            f"Understood. I will load runbook://{svc} and config://ops/environment "
            f"first, then report root-cause checks for {sev.upper()}."
        ),
    ]


if __name__ == "__main__":
    mcp.run(transport="stdio")
