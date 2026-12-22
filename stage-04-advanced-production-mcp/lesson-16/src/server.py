"""Production Remote MCP Server over Streamable HTTP with Auth, Scopes & Rate Limiting."""

from __future__ import annotations

import json
import os
from collections import deque
from datetime import datetime, timezone
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from src.auth import (
    AuthError,
    build_protected_resource_metadata,
    mint_demo_tokens,
    require_scope,
    verify_bearer_token,
)
from src.rate_limit import SlidingWindowRateLimiter
from ui.security_console import render_console_html

RATE_LIMIT_MAX = int(os.environ.get("MCP_RATE_LIMIT_MAX", "5"))
RATE_LIMIT_WINDOW = int(os.environ.get("MCP_RATE_LIMIT_WINDOW_SEC", "60"))
rate_limiter = SlidingWindowRateLimiter(max_requests=RATE_LIMIT_MAX, window_sec=RATE_LIMIT_WINDOW)

INITIAL_DEPLOYMENTS: dict[str, dict[str, Any]] = {
    "api-gateway": {"version": "v2.14.3", "previous": "v2.14.2", "status": "healthy", "replicas": 6},
    "billing-worker": {"version": "v1.9.1", "previous": "v1.9.0", "status": "healthy", "replicas": 4},
}
DEPLOYMENTS: dict[str, dict[str, Any]] = json.loads(json.dumps(INITIAL_DEPLOYMENTS))
AUDIT_LOG: deque[dict[str, Any]] = deque(maxlen=40)

TOOL_DEFINITIONS = [
    {
        "name": "get_deployment_status",
        "description": "Read current release version and replica health for a production service.",
        "required_scope": "mcp:read",
        "inputSchema": {
            "type": "object",
            "properties": {"service": {"type": "string", "default": "api-gateway"}},
        },
    },
    {
        "name": "trigger_rollback",
        "description": "Roll back a production service to its previous known-good release.",
        "required_scope": "mcp:write",
        "inputSchema": {
            "type": "object",
            "properties": {
                "service": {"type": "string", "default": "api-gateway"},
                "reason": {"type": "string", "default": "elevated error rate"},
            },
            "required": ["service"],
        },
    },
]
TOOL_SCOPES = {t["name"]: t["required_scope"] for t in TOOL_DEFINITIONS}


def _record_audit(subject: str, tool: str, status: int, remaining: int | None, detail: str) -> None:
    AUDIT_LOG.appendleft({
        "ts": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
        "subject": subject,
        "tool": tool,
        "status": status,
        "remaining": remaining,
        "detail": detail,
    })


def _execute_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    service = str(args.get("service", "api-gateway"))
    if service not in DEPLOYMENTS:
        return {"error": f"Unknown service '{service}'", "available": list(DEPLOYMENTS.keys())}

    if name == "get_deployment_status":
        return {"service": service, **DEPLOYMENTS[service]}

    if name == "trigger_rollback":
        svc = DEPLOYMENTS[service]
        old_ver = svc["version"]
        svc["version"], svc["previous"] = svc["previous"], old_ver
        svc["status"] = "rolled-back"
        return {
            "action": "rollback_executed",
            "service": service,
            "from_version": old_ver,
            "to_version": svc["version"],
            "reason": str(args.get("reason", "operator request")),
        }

    return {"error": f"Unknown tool '{name}'"}


async def healthz(_request: Request) -> JSONResponse:
    return JSONResponse({
        "status": "ok",
        "service": "prod-remote-mcp-server",
        "version": "1.0.0",
        "rate_limit": f"{RATE_LIMIT_MAX}/{RATE_LIMIT_WINDOW}s",
    })


async def oauth_metadata(request: Request) -> JSONResponse:
    base_url = str(request.base_url).rstrip("/")
    return JSONResponse(build_protected_resource_metadata(base_url))


async def mcp_endpoint(request: Request) -> JSONResponse:
    base_url = str(request.base_url).rstrip("/")
    meta_url = f"{base_url}/.well-known/oauth-protected-resource"

    # Layer 1: OAuth 2.1 / Bearer Token Authentication (401)
    try:
        claims = verify_bearer_token(request.headers.get("authorization"), meta_url)
    except AuthError as err:
        _record_audit("anonymous", "auth", err.status, None, err.code)
        return JSONResponse(
            {"error": err.code, "detail": err.detail},
            status_code=err.status,
            headers={"WWW-Authenticate": err.www_auth},
        )

    # Layer 2: Per-Token Sliding-Window Rate Limiter (429)
    rl = rate_limiter.check(claims.sub)
    rl_headers = {
        "X-RateLimit-Limit": str(rl.limit),
        "X-RateLimit-Remaining": str(rl.remaining),
    }
    if not rl.allowed:
        rl_headers["Retry-After"] = str(rl.retry_after)
        _record_audit(claims.sub, "rate_limit", 429, 0, f"Retry-After {rl.retry_after}s")
        return JSONResponse(
            {
                "error": "rate_limit_exceeded",
                "detail": f"Exceeded {rl.limit} requests per {RATE_LIMIT_WINDOW}s window",
                "retry_after_seconds": rl.retry_after,
            },
            status_code=429,
            headers=rl_headers,
        )

    body = await request.json()
    req_id = body.get("id", 1)
    method = body.get("method", "")
    params = body.get("params") or {}

    if method == "initialize":
        _record_audit(claims.sub, "initialize", 200, rl.remaining, "MCP session ready")
        return JSONResponse(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2025-03-26",
                    "serverInfo": {"name": "prod-deploy-mcp", "version": "1.0.0"},
                    "capabilities": {"tools": {}},
                },
            },
            headers=rl_headers,
        )

    if method == "tools/list":
        _record_audit(claims.sub, "tools/list", 200, rl.remaining, f"{len(TOOL_DEFINITIONS)} tools")
        return JSONResponse(
            {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOL_DEFINITIONS}},
            headers=rl_headers,
        )

    if method == "tools/call":
        tool_name = str(params.get("name", ""))
        tool_args = params.get("arguments") or {}
        required_scope = TOOL_SCOPES.get(tool_name)
        if not required_scope:
            return JSONResponse(
                {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"}},
                status_code=404,
                headers=rl_headers,
            )

        # Layer 3: Scoped Tool Permission Gate (403)
        try:
            require_scope(claims, required_scope)
        except AuthError as err:
            _record_audit(claims.sub, tool_name, 403, rl.remaining, f"needs {required_scope}")
            return JSONResponse(
                {
                    "error": err.code,
                    "detail": err.detail,
                    "tool": tool_name,
                    "required_scope": required_scope,
                    "granted_scopes": list(claims.scopes),
                },
                status_code=403,
                headers={**rl_headers, "WWW-Authenticate": err.www_auth},
            )

        result = _execute_tool(tool_name, tool_args)
        _record_audit(claims.sub, tool_name, 200, rl.remaining, "allowed")
        return JSONResponse(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            },
            headers=rl_headers,
        )

    return JSONResponse(
        {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unsupported method: {method}"}},
        status_code=400,
        headers=rl_headers,
    )


async def console_page(_request: Request) -> HTMLResponse:
    return HTMLResponse(render_console_html())


async def demo_tokens(_request: Request) -> JSONResponse:
    return JSONResponse(mint_demo_tokens())


async def audit_state(_request: Request) -> JSONResponse:
    return JSONResponse({
        "deployments": DEPLOYMENTS,
        "rate_limits": rate_limiter.snapshot(),
        "audit": list(AUDIT_LOG),
        "limit_max": RATE_LIMIT_MAX,
        "window_sec": RATE_LIMIT_WINDOW,
    })


async def reset_state(_request: Request) -> JSONResponse:
    rate_limiter.reset()
    DEPLOYMENTS.clear()
    DEPLOYMENTS.update(json.loads(json.dumps(INITIAL_DEPLOYMENTS)))
    AUDIT_LOG.clear()
    return JSONResponse({"status": "reset"})


app = Starlette(
    routes=[
        Route("/healthz", healthz, methods=["GET"]),
        Route("/.well-known/oauth-protected-resource", oauth_metadata, methods=["GET"]),
        Route("/mcp", mcp_endpoint, methods=["POST"]),
        Route("/console", console_page, methods=["GET"]),
        Route("/api/demo-tokens", demo_tokens, methods=["GET"]),
        Route("/api/audit", audit_state, methods=["GET"]),
        Route("/api/reset-limits", reset_state, methods=["POST"]),
    ]
)

if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("MCP_PORT", "3016"))
    uvicorn.run("src.server:app", host="127.0.0.1", port=port, log_level="info")
