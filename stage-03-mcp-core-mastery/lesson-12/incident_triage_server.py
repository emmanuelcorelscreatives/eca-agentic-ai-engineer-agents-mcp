"""Stage 3 Finale — Incident Triage FastMCP Server for Live Inspector Debugging."""

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("incident-triage-server")

INCIDENTS: dict[str, dict] = {
    "INC-401": {
        "id": "INC-401",
        "service": "payments-api",
        "severity": "critical",
        "error_rate_pct": 14.8,
        "p99_latency_ms": 2480,
        "owner": "checkout-team",
    },
    "INC-402": {
        "id": "INC-402",
        "service": "auth-gateway",
        "severity": "high",
        "error_rate_pct": 4.2,
        "p99_latency_ms": 910,
        "owner": "identity-team",
    },
    "INC-403": {
        "id": "INC-403",
        "service": "search-indexer",
        "severity": "medium",
        "error_rate_pct": 1.1,
        "p99_latency_ms": 430,
        "owner": "discovery-team",
    },
}

RUNBOOKS: dict[str, str] = {
    "payments-api": "1. Check Stripe webhook queue depth. 2. Fail over to backup gateway. 3. Page sre-payments.",
    "auth-gateway": "1. Inspect JWT signing key cache. 2. Check Redis session latency. 3. Page sre-identity.",
    "search-indexer": "1. Pause bulk re-indexing. 2. Verify Elasticsearch heap < 75%. 3. Page sre-search.",
}


@mcp.tool()
def list_open_incidents(severity: str = "all") -> dict:
    """List currently open production incidents, optionally filtered by severity."""
    level = severity.strip().lower()
    items = [
        inc for inc in INCIDENTS.values()
        if level == "all" or inc["severity"] == level
    ]
    return {"filter": level, "count": len(items), "incidents": items}


@mcp.tool()
def escalate_incident(incident_id: str, priority: int, oncall_team: str) -> dict:
    """Escalate an open incident to an on-call team with an SLA target."""
    if incident_id not in INCIDENTS:
        raise ValueError(f"Unknown incident_id: {incident_id}")
    if priority not in (1, 2, 3):
        raise ValueError("priority must be 1, 2, or 3")

    ticket = INCIDENTS[incident_id]
    sla_map = {1: 15, 2: 30, 3: 60}
    return {
        "incident_id": ticket["id"],
        "service": ticket["service"],
        "severity": ticket["sev_level"],
        "priority": f"P{priority}",
        "oncall_team": oncall_team,
        "sla_minutes": sla_map[priority],
        "status": "escalated",
    }


@mcp.resource("incident://status/summary")
def incident_status_summary() -> str:
    """Return a concise plain-text summary of active production incidents."""
    critical = sum(1 for i in INCIDENTS.values() if i["severity"] == "critical")
    return (
        f"Active incidents: {len(INCIDENTS)} total | "
        f"Critical: {critical} | "
        f"Highest p99 latency: 2480ms (payments-api)"
    )


@mcp.resource("incident://service/{service_name}/runbook")
def service_runbook(service_name: str) -> str:
    """Fetch the on-call triage runbook for a specific microservice."""
    if service_name not in RUNBOOKS:
        raise ValueError(f"No runbook registered for service: {service_name}")
    return f"Runbook for {service_name}: {RUNBOOKS[service_name]}"


@mcp.prompt()
def postmortem_draft(incident_id: str, audience: str = "engineering") -> str:
    """Generate a structured postmortem prompt for an incident."""
    ticket = INCIDENTS.get(incident_id)
    if not ticket:
        return f"Draft a brief inquiry requesting details for unknown incident {incident_id}."
    return (
        f"Write a {audience}-focused postmortem for {ticket['id']} on {ticket['service']} "
        f"(severity: {ticket['severity']}, error rate: {ticket['error_rate_pct']}%, "
        f"p99 latency: {ticket['p99_latency_ms']}ms). Include timeline, root cause, and action items."
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
