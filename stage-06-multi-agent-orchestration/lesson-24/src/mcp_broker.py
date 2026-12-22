#!/usr/bin/env python3
"""Policy-Enforced Multi-Agent MCP Broker.
Enforces Layer 1 (least-privilege MCP server mount + scope gate per agent role)
and coordinates Layer 2 (signed capability tokens + correlation audit logging)
over real FastMCP stdio subprocesses."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
from contextlib import AsyncExitStack
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVERS_DIR = PROJECT_ROOT / "servers"
SIGNING_SECRET = os.environ.get("ECA_MCP_SIGNING_SECRET", "eca-lesson24-scoped-mcp-secret").encode()

SERVER_REGISTRY: dict[str, dict[str, Any]] = {
    "shared_kb_mcp": {
        "script": str(SERVERS_DIR / "shared_kb_mcp.py"),
        "required_scope": "kb:read",
        "tier": "shared-read-only",
    },
    "telemetry_ro_mcp": {
        "script": str(SERVERS_DIR / "telemetry_ro_mcp.py"),
        "required_scope": "telemetry:read",
        "tier": "scoped-read-only",
    },
    "ops_write_mcp": {
        "script": str(SERVERS_DIR / "ops_write_mcp.py"),
        "required_scope": "ops:write",
        "tier": "scoped-privileged-write",
    },
}


@dataclass(frozen=True)
class AgentCapabilityProfile:
    role: str
    display_name: str
    allowed_servers: tuple[str, ...]
    scopes: tuple[str, ...]


CAPABILITY_PROFILES: dict[str, AgentCapabilityProfile] = {
    "triage": AgentCapabilityProfile(
        role="triage",
        display_name="TriageAgent",
        allowed_servers=("shared_kb_mcp",),
        scopes=("kb:read",),
    ),
    "investigator": AgentCapabilityProfile(
        role="investigator",
        display_name="InvestigatorAgent",
        allowed_servers=("shared_kb_mcp", "telemetry_ro_mcp"),
        scopes=("kb:read", "telemetry:read"),
    ),
    "remediator": AgentCapabilityProfile(
        role="remediator",
        display_name="RemediatorAgent",
        allowed_servers=("shared_kb_mcp", "ops_write_mcp"),
        scopes=("kb:read", "ops:write"),
    ),
}


@dataclass
class AuditEvent:
    seq: int
    timestamp: str
    correlation_id: str
    agent_role: str
    server_name: str
    tool_name: str
    decision: str
    http_code: int
    error_code: str
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def mint_capability_token(role: str, scopes: tuple[str, ...]) -> str:
    """Mint an HMAC-SHA256 signed capability token bound to an agent role and scopes."""
    scopes_str = ",".join(scopes)
    payload = f"{role}.{scopes_str}".encode()
    sig = hmac.new(SIGNING_SECRET, payload, hashlib.sha256).hexdigest()[:24]
    return f"{role}.{scopes_str}.{sig}"


class ScopedMCPBroker:
    """Manages real FastMCP stdio sessions scoped strictly to each agent's capability profile."""

    def __init__(self, correlation_id: str) -> None:
        self.correlation_id = correlation_id
        self.audit_log: list[AuditEvent] = []
        self._stack = AsyncExitStack()
        self._sessions: dict[str, dict[str, ClientSession]] = {}

    async def __aenter__(self) -> "ScopedMCPBroker":
        await self._stack.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self._stack.__aexit__(exc_type, exc, tb)

    async def mount_agent(self, role: str) -> list[str]:
        """Spawn and initialize ONLY the MCP servers allowed for this agent role."""
        profile = CAPABILITY_PROFILES[role]
        role_sessions: dict[str, ClientSession] = {}
        for server_name in profile.allowed_servers:
            meta = SERVER_REGISTRY[server_name]
            params = StdioServerParameters(
                command=sys.executable,
                args=[meta["script"]],
                env={**os.environ},
            )
            read_stream, write_stream = await self._stack.enter_async_context(stdio_client(params, errlog=open(os.devnull, "w")))
            session = await self._stack.enter_async_context(ClientSession(read_stream, write_stream))
            await session.initialize()
            role_sessions[server_name] = session
        self._sessions[role] = role_sessions
        return list(role_sessions.keys())

    async def list_agent_tools(self, role: str) -> dict[str, list[str]]:
        """Discover live MCP tools mounted inside this agent's scoped session registry."""
        discovered: dict[str, list[str]] = {}
        for server_name, session in self._sessions.get(role, {}).items():
            tools_resp = await session.list_tools()
            discovered[server_name] = [t.name for t in tools_resp.tools]
        return discovered

    def _record_audit(
        self,
        agent_role: str,
        server_name: str,
        tool_name: str,
        decision: str,
        http_code: int,
        error_code: str,
        summary: str,
    ) -> AuditEvent:
        evt = AuditEvent(
            seq=len(self.audit_log) + 1,
            timestamp=datetime.now(timezone.utc).strftime("%H:%M:%S.%f")[:-3] + "Z",
            correlation_id=self.correlation_id,
            agent_role=agent_role,
            server_name=server_name,
            tool_name=tool_name,
            decision=decision,
            http_code=http_code,
            error_code=error_code,
            summary=summary,
        )
        self.audit_log.append(evt)
        return evt

    async def call_tool(
        self,
        agent_role: str,
        server_name: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Policy-enforced MCP tool call. Blocks unmounted servers or missing scopes with 403."""
        profile = CAPABILITY_PROFILES[agent_role]
        server_meta = SERVER_REGISTRY.get(server_name)
        if not server_meta:
            err = {
                "status": "error",
                "http_code": 403,
                "error_code": "UNKNOWN_SERVER",
                "detail": f"Server {server_name} is not registered",
            }
            self._record_audit(agent_role, server_name, tool_name, "DENY", 403, "UNKNOWN_SERVER", err["detail"])
            return err

        req_scope = server_meta["required_scope"]
        if server_name not in profile.allowed_servers or req_scope not in profile.scopes:
            detail = f"SCOPE_DENIED: role={agent_role} lacks {req_scope} ({server_name} not mounted)"
            err = {
                "status": "error",
                "http_code": 403,
                "error_code": "SCOPE_DENIED",
                "detail": detail,
            }
            self._record_audit(agent_role, server_name, tool_name, "DENY", 403, "SCOPE_DENIED", detail)
            return err

        session = self._sessions[agent_role][server_name]
        result = await session.call_tool(tool_name, arguments)
        raw_text = result.content[0].text if result.content else "{}"
        parsed = json.loads(raw_text)

        if parsed.get("status") == "error":
            code = int(parsed.get("http_code", 403))
            ecode = str(parsed.get("error_code", "MCP_ERROR"))
            self._record_audit(
                agent_role, server_name, tool_name, "DENY", code, ecode, parsed.get("detail", ecode)
            )
            return parsed

        summary = f"{server_name}.{tool_name} -> OK"
        self._record_audit(agent_role, server_name, tool_name, "ALLOW", 200, "NONE", summary)
        return parsed
