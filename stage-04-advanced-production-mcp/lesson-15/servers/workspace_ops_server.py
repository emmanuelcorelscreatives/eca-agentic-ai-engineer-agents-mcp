#!/usr/bin/env python3
"""Workspace Operations MCP Server (Lesson 15).

One custom MCP server exposing 3 tools and 1 resource that connects cleanly to
Cursor (.cursor/mcp.json), Claude Desktop (claude_desktop_config.json), and
Custom CLI Agent Hosts over either STDIO or Streamable HTTP with zero code changes.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# CRITICAL FOR STDIO HOSTS: Never write logs to stdout!
# stdout is reserved exclusively for JSON-RPC 2.0 frames.
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="[workspace-ops] %(levelname)s %(message)s",
)
logger = logging.getLogger("workspace-ops")

WORKSPACE_ROOT = Path(
    os.environ.get("WORKSPACE_ROOT", Path(__file__).resolve().parent.parent / "sample_workspace")
).resolve()
OPS_ENV = os.environ.get("OPS_ENV", "staging")

SERVICES = {
    "api-gateway": {"status": "healthy", "port": 8080, "latency_ms": 14, "version": "2.4.1"},
    "auth-worker": {"status": "healthy", "port": 8081, "latency_ms": 9, "version": "1.9.0"},
    "mcp-proxy": {"status": "degraded", "port": 3015, "latency_ms": 142, "version": "1.2.0"},
    "billing-db": {"status": "healthy", "port": 5432, "latency_ms": 6, "version": "16.4"},
}

mcp = FastMCP(
    "workspace-ops",
    instructions="Workspace Operations MCP server for host configuration labs.",
)


@mcp.tool()
def list_project_files(subdir: str = ".") -> dict:
    """List files in the configured WORKSPACE_ROOT or a safe relative subdirectory."""
    target = (WORKSPACE_ROOT / subdir).resolve()
    if not str(target).startswith(str(WORKSPACE_ROOT)):
        return {"error": "Path escapes WORKSPACE_ROOT", "subdir": subdir}
    if not target.exists():
        return {"error": "Directory not found", "subdir": subdir}

    entries = []
    for p in sorted(target.rglob("*")):
        if p.is_file():
            rel = str(p.relative_to(WORKSPACE_ROOT))
            entries.append({"path": rel, "bytes": p.stat().st_size})
    logger.info("list_project_files subdir=%s count=%d", subdir, len(entries))
    return {
        "env": OPS_ENV,
        "workspace_root": WORKSPACE_ROOT.name,
        "file_count": len(entries),
        "files": entries,
    }


@mcp.tool()
def search_runbooks(query: str) -> dict:
    """Search operational markdown runbooks under sample_workspace/runbooks."""
    runbook_dir = WORKSPACE_ROOT / "runbooks"
    needle = query.strip().lower()
    matches = []
    if runbook_dir.exists():
        for md in sorted(runbook_dir.glob("*.md")):
            for lineno, line in enumerate(md.read_text(encoding="utf-8").splitlines(), start=1):
                if needle in line.lower():
                    matches.append({
                        "file": f"runbooks/{md.name}",
                        "line": lineno,
                        "snippet": line.strip(),
                    })
    logger.info("search_runbooks query=%r matches=%d", query, len(matches))
    return {"query": query, "match_count": len(matches), "matches": matches}


@mcp.tool()
def check_service_health(service_name: str) -> dict:
    """Return health status, port, and latency for a named workspace service."""
    key = service_name.strip().lower()
    if key not in SERVICES:
        return {
            "service": service_name,
            "status": "unknown",
            "available_services": sorted(SERVICES.keys()),
        }
    info = SERVICES[key]
    logger.info("check_service_health service=%s status=%s", key, info["status"])
    return {"service": key, "env": OPS_ENV, **info}


@mcp.resource("workspace://config/host-matrix")
def host_matrix() -> str:
    """Expose supported MCP host configurations and transports as a read-only resource."""
    return json.dumps(
        {
            "server": "workspace-ops",
            "env": OPS_ENV,
            "transports": ["stdio", "streamable-http"],
            "http_endpoint": "http://127.0.0.1:3015/mcp",
            "compatible_hosts": [
                {"host": "Cursor", "config": ".cursor/mcp.json", "transports": ["stdio", "streamable-http"]},
                {"host": "Claude Desktop", "config": "claude_desktop_config.json", "transports": ["stdio"]},
                {"host": "Custom CLI Agent", "config": "any mcpServers JSON", "transports": ["stdio", "streamable-http"]},
            ],
        },
        indent=2,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Workspace Operations MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="stdio",
        help="MCP transport to run (default: stdio)",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3015)
    args = parser.parse_args()

    logger.info("Starting workspace-ops server via %s (OPS_ENV=%s)", args.transport, OPS_ENV)
    if args.transport == "streamable-http":
        mcp.settings.host = args.host
        mcp.settings.port = args.port
        mcp.run(transport="streamable-http")
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
