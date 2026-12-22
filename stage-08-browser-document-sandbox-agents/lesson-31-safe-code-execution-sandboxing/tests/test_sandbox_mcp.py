"""Automated Pytest verification suite for Stage 8, Lesson 31 (8 tests)."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from sandbox_inspector_app import app
from sandbox_policy import SandboxPolicy, build_docker_command, validate_policy_flags
from sandbox_runner import execute_in_sandbox

LAB_DIR = Path(__file__).resolve().parent.parent


def test_hardened_docker_policy_builder():
    cmd = build_docker_command(SandboxPolicy())
    joined = " ".join(cmd)
    for flag in ["--rm", "--network=none", "--read-only", "--memory=128m", "--cpus=0.5", "--pids-limit=64", "--cap-drop=ALL", "no-new-privileges"]:
        assert flag in joined
    audit = validate_policy_flags(cmd)
    assert audit.is_safe is True
    assert audit.score == 100


def test_policy_validator_blocks_privileged_and_host_net():
    unsafe = ["docker", "run", "--privileged", "--network=host", "python:3.12-slim", "agent.py"]
    audit = validate_policy_flags(unsafe)
    assert audit.is_safe is False
    assert any("--privileged" in v for v in audit.violations)
    assert any("--network=host" in v for v in audit.violations)


def test_safe_python_execution_succeeds():
    res = execute_in_sandbox("print(sum([42800, 51400, 38900]))", label="pytest_safe")
    assert res.exit_code == 0
    assert res.verdict == "ALLOWED_CLEAN"
    assert res.stdout == "133100"


def test_outbound_network_is_blocked():
    code = "import socket; socket.create_connection(('1.1.1.1', 443), timeout=2)"
    res = execute_in_sandbox(code, label="pytest_net_block")
    assert res.exit_code != 0
    assert res.verdict == "BLOCKED_NETWORK"


def test_readonly_rootfs_write_is_blocked():
    code = "open('/usr/pwned.txt', 'w').write('nope')"
    res = execute_in_sandbox(code, label="pytest_ro_block")
    assert res.exit_code != 0
    assert res.verdict == "BLOCKED_READONLY_FS"


def test_sensitive_etc_shadow_is_blocked():
    code = "open('/etc/shadow', 'r').read()"
    res = execute_in_sandbox(code, label="pytest_shadow_block")
    assert res.exit_code != 0
    assert res.verdict == "BLOCKED_SENSITIVE_PATH"


def test_infinite_loop_timeout_is_killed():
    policy = SandboxPolicy(timeout_sec=1.0)
    res = execute_in_sandbox("while True:\n    pass", policy=policy, label="pytest_timeout")
    assert res.timed_out is True
    assert res.exit_code == 124
    assert res.verdict == "BLOCKED_TIMEOUT"


def test_mcp_stdio_session_and_fastapi_inspector():
    async def run_mcp():
        params = StdioServerParameters(
            command=sys.executable,
            args=[str(LAB_DIR / "sandbox_mcp_server.py")],
            cwd=str(LAB_DIR),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                names = {t.name for t in tools.tools}
                assert {"build_docker_policy", "validate_sandbox_policy", "execute_sandboxed_python", "inspect_audit_log"} <= names
                resp = await session.call_tool("execute_sandboxed_python", {"code": "print('mcp_ok')", "label": "pytest_mcp"})
                data = json.loads(resp.content[0].text)
                assert data["verdict"] == "ALLOWED_CLEAN"
                assert data["stdout"] == "mcp_ok"

    asyncio.run(run_mcp())
    client = TestClient(app)
    status = client.get("/api/status")
    assert status.status_code == 200
    assert "--network=none" in status.json()["docker_command"]
