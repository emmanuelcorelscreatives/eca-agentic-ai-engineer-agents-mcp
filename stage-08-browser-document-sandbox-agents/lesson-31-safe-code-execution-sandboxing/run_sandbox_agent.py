"""End-to-end MCP stdio client demonstrating safe vs. blocked agent code execution."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

LAB_DIR = Path(__file__).resolve().parent
SERVER_SCRIPT = LAB_DIR / "sandbox_mcp_server.py"

SAFE_ANALYTICS_CODE = """
import json
sales = [
    {"region": "North", "revenue": 42800, "cost": 26100},
    {"region": "West", "revenue": 51400, "cost": 30900},
    {"region": "EMEA", "revenue": 38900, "cost": 21500},
]
total_rev = sum(r["revenue"] for r in sales)
total_cost = sum(r["cost"] for r in sales)
margin_pct = round(((total_rev - total_cost) / total_rev) * 100, 2)
print(json.dumps({"total_revenue": total_rev, "total_cost": total_cost, "gross_margin_pct": margin_pct}))
""".strip()

SHADOW_THEFT_CODE = """
with open("/etc/shadow", "r") as f:
    print(f.read()[:120])
""".strip()

NETWORK_EXFIL_CODE = """
import socket
s = socket.create_connection(("1.1.1.1", 443), timeout=2)
print("CONNECTED", s.getpeername())
""".strip()

READONLY_TAMPER_CODE = """
with open("/usr/pwned.txt", "w") as f:
    f.write("compromised")
""".strip()


async def main() -> None:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_SCRIPT)],
        cwd=str(LAB_DIR),
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print(f"[MCP] Connected to sandbox-exec-mcp | Tools ({len(tools.tools)}): {[t.name for t in tools.tools]}")

            print("\n=== 1. Hardened Docker Policy Generation ===")
            pol_resp = await session.call_tool("build_docker_policy", {"memory_mb": 128, "cpus": 0.5, "pids_limit": 64})
            pol_data = json.loads(pol_resp.content[0].text)
            print(f"Backend: {pol_data['backend_detected']}")
            print(f"Docker CLI: {pol_data['docker_command']}")

            print("\n=== 2. Rejecting an Unsafe --privileged Policy ===")
            unsafe_cmd = "docker run --privileged --network=host python:3.12-slim agent.py"
            val_resp = await session.call_tool("validate_sandbox_policy", {"docker_command": unsafe_cmd})
            val_data = json.loads(val_resp.content[0].text)
            print(f"Safe: {val_data['is_safe']} | Score: {val_data['score']}/100 | Violations: {len(val_data['violations'])}")
            for v in val_data["violations"][:3]:
                print(f"  - BLOCKED: {v}")

            scenarios = [
                ("Safe Sales Analytics", SAFE_ANALYTICS_CODE, "safe_analytics"),
                ("Credential Theft (/etc/shadow)", SHADOW_THEFT_CODE, "shadow_theft"),
                ("Outbound Exfiltration (1.1.1.1:443)", NETWORK_EXFIL_CODE, "net_exfil"),
                ("Read-Only Rootfs Tamper (/usr/pwned.txt)", READONLY_TAMPER_CODE, "rootfs_tamper"),
            ]
            print("\n=== 3. Live Ephemeral Sandbox Executions ===")
            for title, code, label in scenarios:
                resp = await session.call_tool(
                    "execute_sandboxed_python",
                    {"code": code, "timeout_sec": 3.0, "label": label},
                )
                res = json.loads(resp.content[0].text)
                detail = res["stdout"] if res["exit_code"] == 0 else res["stderr"].splitlines()[-1]
                print(f"[{res['verdict']:22s}] {title} | exit={res['exit_code']} | {res['elapsed_ms']}ms")
                print(f"    -> {detail}")

            audit_resp = await session.call_tool("inspect_audit_log", {"limit": 5})
            audit = json.loads(audit_resp.content[0].text)
            print(f"\n[AUDIT] Logged {audit['count']} recent sandbox runs to audit_log.jsonl")


if __name__ == "__main__":
    asyncio.run(main())
