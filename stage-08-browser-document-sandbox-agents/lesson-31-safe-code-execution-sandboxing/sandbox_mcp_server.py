"""4-Tool MCP Server for Safe Ephemeral Code-Execution Sandboxing (Stage 8, Lesson 31)."""

from __future__ import annotations

import json
from mcp.server.fastmcp import FastMCP

from sandbox_policy import (
    SandboxPolicy,
    build_docker_command,
    detect_runtime_backend,
    validate_policy_flags,
)
from sandbox_runner import execute_in_sandbox, read_audit_log

mcp = FastMCP("sandbox-exec-mcp")


@mcp.tool()
def build_docker_policy(
    memory_mb: int = 128,
    cpus: float = 0.5,
    pids_limit: int = 64,
    timeout_sec: float = 4.0,
) -> str:
    """Build a hardened ephemeral docker run command with strict resource and isolation limits."""
    policy = SandboxPolicy(
        memory_mb=memory_mb,
        cpus=cpus,
        pids_limit=pids_limit,
        timeout_sec=timeout_sec,
    )
    cmd = build_docker_command(policy)
    return json.dumps({
        "backend_detected": detect_runtime_backend(),
        "docker_command": " ".join(cmd),
        "args": cmd,
        "policy": policy.model_dump(),
    }, indent=2)


@mcp.tool()
def validate_sandbox_policy(docker_command: str) -> str:
    """Audit a proposed docker run command and reject unsafe flags like --privileged or --network=host."""
    result = validate_policy_flags(docker_command.split())
    return result.model_dump_json(indent=2)


@mcp.tool()
def execute_sandboxed_python(
    code: str,
    timeout_sec: float = 4.0,
    label: str = "mcp_agent_run",
) -> str:
    """Execute untrusted agent-generated Python code inside an ephemeral isolated sandbox."""
    policy = SandboxPolicy(timeout_sec=min(max(timeout_sec, 0.5), 10.0))
    res = execute_in_sandbox(code=code, policy=policy, label=label)
    return res.model_dump_json(indent=2)


@mcp.tool()
def inspect_audit_log(limit: int = 10) -> str:
    """Return the most recent sandbox execution audit records."""
    rows = read_audit_log(limit=max(1, min(limit, 50)))
    return json.dumps({"count": len(rows), "records": rows}, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
