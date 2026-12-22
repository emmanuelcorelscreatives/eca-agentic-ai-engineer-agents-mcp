#!/usr/bin/env python3
"""Privileged Scoped Write MCP Server (ops_write_mcp).
Mounted ONLY by RemediatorAgent. Enforces server-side HMAC capability token (ops:write)
and explicit approval_id on every mutating tool call."""

import hashlib
import hmac
import json
import os
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ops-write-mcp")
SIGNING_SECRET = os.environ.get("ECA_MCP_SIGNING_SECRET", "eca-lesson24-scoped-mcp-secret").encode()


def _verify_write_guard(cap_token: str, approval_id: str) -> dict | None:
    """Verify signed capability token has ops:write scope AND approval_id is valid."""
    parts = (cap_token or "").split(".")
    if len(parts) != 3:
        return {
            "status": "error",
            "http_code": 403,
            "error_code": "SCOPE_DENIED",
            "detail": "Malformed capability token; ops:write scope required",
        }
    role, scopes_str, sig = parts
    payload = f"{role}.{scopes_str}".encode()
    expected = hmac.new(SIGNING_SECRET, payload, hashlib.sha256).hexdigest()[:24]
    if not hmac.compare_digest(sig, expected):
        return {
            "status": "error",
            "http_code": 403,
            "error_code": "SCOPE_DENIED",
            "detail": f"Invalid token signature for role={role}",
        }
    scopes = set(scopes_str.split(","))
    if "ops:write" not in scopes:
        return {
            "status": "error",
            "http_code": 403,
            "error_code": "SCOPE_DENIED",
            "detail": f"role={role} lacks required scope ops:write",
        }
    if not approval_id or not approval_id.startswith("APR-"):
        return {
            "status": "error",
            "http_code": 403,
            "error_code": "APPROVAL_REQUIRED",
            "detail": "Valid human approval_id (APR-*) required for ops_write_mcp mutations",
        }
    return None


@mcp.tool()
def restart_worker_pool(service: str, pool_name: str, cap_token: str, approval_id: str) -> str:
    """Restart a deadlocked worker pool (requires ops:write token + APR-* approval_id)."""
    err = _verify_write_guard(cap_token, approval_id)
    if err:
        return json.dumps(err)
    return json.dumps({
        "status": "ok",
        "http_code": 200,
        "action": "restart_worker_pool",
        "service": service,
        "pool_name": pool_name,
        "approval_id": approval_id,
        "workers_restored": "16/16",
        "post_restart_p99_ms": 184,
        "post_restart_error_rate_pct": 0.12,
    })


@mcp.tool()
def apply_rate_limit(service: str, rps_limit: int, cap_token: str, approval_id: str) -> str:
    """Apply an edge rate limit to protect a degraded service."""
    err = _verify_write_guard(cap_token, approval_id)
    if err:
        return json.dumps(err)
    return json.dumps({
        "status": "ok",
        "http_code": 200,
        "action": "apply_rate_limit",
        "service": service,
        "rps_limit": rps_limit,
        "approval_id": approval_id,
    })


@mcp.tool()
def rollback_release(service: str, target_version: str, cap_token: str, approval_id: str) -> str:
    """Roll back a production service release (requires ops:write token + APR-* approval_id)."""
    err = _verify_write_guard(cap_token, approval_id)
    if err:
        return json.dumps(err)
    return json.dumps({
        "status": "ok",
        "http_code": 200,
        "action": "rollback_release",
        "service": service,
        "rolled_back_to": target_version,
        "approval_id": approval_id,
    })


if __name__ == "__main__":
    mcp.run(transport="stdio")
