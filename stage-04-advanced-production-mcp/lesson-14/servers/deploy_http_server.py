#!/usr/bin/env python3
"""Server 2: Release & Deployment Pipeline MCP Server (Streamable HTTP)."""

import json
import sys
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("deploy-http-server")


@mcp.tool()
def get_status(service: str = "payments-api") -> str:
    """Return release pipeline and deployment status for a service."""
    pipeline = {
        "server": "deploy-http-server",
        "transport": "streamable_http",
        "service": service,
        "current_version": "v2.14.3",
        "candidate_version": "v2.15.0-rc2",
        "pipeline_state": "awaiting_approval",
        "environment": "production",
    }
    return json.dumps(pipeline, indent=2)


@mcp.tool()
def approve_release(
    service: str = "payments-api",
    version: str = "v2.15.0-rc2",
    approver: str = "emmanuel-corels",
) -> str:
    """Approve a pending release candidate for production rollout."""
    receipt = {
        "server": "deploy-http-server",
        "transport": "streamable_http",
        "approval_id": "APR-2026-0814",
        "status": "approved",
        "service": service,
        "version": version,
        "approver": approver,
    }
    return json.dumps(receipt, indent=2)


if __name__ == "__main__":
    print(
        "[deploy-http-server] Listening on http://127.0.0.1:3014/mcp (Streamable HTTP)",
        file=sys.stderr,
        flush=True,
    )
    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=3014,
        streamable_http_path="/mcp",
    )
