#!/usr/bin/env python3
"""Server 1: Operations Telemetry & Incident MCP Server (Local STDIO)."""

import json
import sys
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("ops-stdio-server")

INCIDENTS = [
    {
        "id": "INC-401",
        "service": "payments-api",
        "severity": "high",
        "summary": "Elevated 502 error rate on EU checkout gateway",
        "owner": "sre-oncall",
    },
    {
        "id": "INC-402",
        "service": "checkout-worker",
        "severity": "medium",
        "summary": "Queue lag crossed 450 pending jobs",
        "owner": "platform-eng",
    },
    {
        "id": "INC-403",
        "service": "search-indexer",
        "severity": "low",
        "summary": "Nightly shard compaction delayed by 12 minutes",
        "owner": "search-team",
    },
]


@mcp.tool()
def get_status(service: str = "payments-api") -> str:
    """Return live operational health telemetry for a production service."""
    health = {
        "server": "ops-stdio-server",
        "transport": "stdio",
        "service": service,
        "state": "degraded" if service == "payments-api" else "healthy",
        "active_alerts": 2 if service == "payments-api" else 0,
        "error_rate": "3.8%" if service == "payments-api" else "0.1%",
        "uptime_30d": "99.42%" if service == "payments-api" else "99.98%",
    }
    return json.dumps(health, indent=2)


@mcp.tool()
def list_incidents(severity: str = "all") -> str:
    """List active production incidents, optionally filtered by severity."""
    level = severity.lower().strip()
    items = INCIDENTS if level == "all" else [i for i in INCIDENTS if i["severity"] == level]
    payload = {
        "server": "ops-stdio-server",
        "filter": level,
        "count": len(items),
        "incidents": items,
    }
    return json.dumps(payload, indent=2)


if __name__ == "__main__":
    print("[ops-stdio-server] Starting over STDIO transport", file=sys.stderr, flush=True)
    mcp.run(transport="stdio")
