#!/usr/bin/env python3
"""Scoped Read-Only Telemetry MCP Server (telemetry_ro_mcp).
Mounted ONLY by InvestigatorAgent. Strictly read-only — cannot mutate production state."""

import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("telemetry-ro-mcp")

METRICS_SNAPSHOT = {
    "payments-gateway": {
        "service": "payments-gateway",
        "window_min": 15,
        "p99_ms": 4920,
        "error_rate_pct": 21.6,
        "active_workers": 2,
        "pool_capacity": 16,
        "saturated_pool": "stripe-webhook-workers",
        "deployed_release": "v2.15.0",
    }
}

ERROR_LOGS = {
    "payments-gateway": [
        "08:41:02Z ERROR WorkerPoolDeadlockError pool=stripe-webhook-workers waiting=14/16 release=v2.15.0",
        "08:41:09Z ERROR WebhookDispatchTimeout p99_ms=4920 upstream=stripe-events retry_queue=612",
        "08:41:14Z WARN  CircuitBreakerHalfOpen service=payments-gateway error_rate=21.6%",
    ]
}


@mcp.tool()
def query_metrics(service: str, window_min: int = 15) -> str:
    """Query live read-only latency, error rate, and worker saturation metrics."""
    snap = METRICS_SNAPSHOT.get(service)
    if not snap:
        return json.dumps({"status": "not_found", "service": service})
    data = {**snap, "window_min": window_min}
    return json.dumps({"status": "ok", "access": "scoped-telemetry-ro", "metrics": data})


@mcp.tool()
def fetch_error_logs(service: str, limit: int = 5) -> str:
    """Fetch recent read-only structured error logs for root-cause analysis."""
    logs = ERROR_LOGS.get(service, [])[:limit]
    return json.dumps({
        "status": "ok",
        "access": "scoped-telemetry-ro",
        "service": service,
        "count": len(logs),
        "logs": logs,
    })


if __name__ == "__main__":
    mcp.run(transport="stdio")
