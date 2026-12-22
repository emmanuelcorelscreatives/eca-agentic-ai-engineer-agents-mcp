#!/usr/bin/env python3
"""Custom Multi-Server MCP Client: Dynamic Tool Discovery & Namespaced Routing."""

import asyncio
import json
import time
from contextlib import AsyncExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PROJECT_ROOT / "servers.json"


@dataclass
class ToolRoute:
    namespaced_name: str
    server_name: str
    original_name: str
    transport: str
    description: str
    input_schema: dict[str, Any]
    session: ClientSession


class MultiServerMCPRouter:
    """Connects one client to multiple MCP servers across STDIO and Streamable HTTP."""

    def __init__(self, config_path: Path = DEFAULT_CONFIG):
        self.config_path = config_path
        self.stack = AsyncExitStack()
        self.servers_meta: dict[str, dict[str, Any]] = {}
        self.sessions: dict[str, ClientSession] = {}
        self.registry: dict[str, ToolRoute] = {}
        self.collisions: dict[str, list[str]] = {}

    async def connect_all(self) -> None:
        config = json.loads(self.config_path.read_text(encoding="utf-8"))
        raw_owners: dict[str, list[str]] = {}

        for server_name, cfg in config["servers"].items():
            transport = cfg["transport"]
            if transport == "stdio":
                params = StdioServerParameters(
                    command=cfg["command"],
                    args=cfg.get("args", []),
                    cwd=str(PROJECT_ROOT),
                )
                read_stream, write_stream = await self.stack.enter_async_context(
                    stdio_client(params)
                )
                endpoint = f"{cfg['command']} {' '.join(cfg.get('args', []))}"
            elif transport == "streamable_http":
                read_stream, write_stream = await self.stack.enter_async_context(
                    streamable_http_client(cfg["url"])
                )
                endpoint = cfg["url"]
            else:
                raise ValueError(f"Unsupported transport: {transport}")

            session = await self.stack.enter_async_context(
                ClientSession(read_stream, write_stream)
            )
            init_result = await session.initialize()
            tools_result = await session.list_tools()

            self.sessions[server_name] = session
            self.servers_meta[server_name] = {
                "name": server_name,
                "transport": transport,
                "endpoint": endpoint,
                "description": cfg.get("description", ""),
                "server_info": init_result.server_info.name if init_result.server_info else server_name,
                "tool_count": len(tools_result.tools),
            }

            for tool in tools_result.tools:
                raw_owners.setdefault(tool.name, []).append(server_name)
                namespaced = f"{server_name}__{tool.name}"
                self.registry[namespaced] = ToolRoute(
                    namespaced_name=namespaced,
                    server_name=server_name,
                    original_name=tool.name,
                    transport=transport,
                    description=(tool.description or "").strip(),
                    input_schema=tool.input_schema or {"type": "object", "properties": {}},
                    session=session,
                )

        self.collisions = {
            raw_name: owners
            for raw_name, owners in raw_owners.items()
            if len(owners) > 1
        }

    async def call_tool(
        self, namespaced_name: str, arguments: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if namespaced_name not in self.registry:
            raise KeyError(f"Unknown namespaced tool: {namespaced_name}")

        route = self.registry[namespaced_name]
        args = arguments or {}
        started = time.perf_counter()
        result = await route.session.call_tool(route.original_name, args)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)

        text_chunks = [
            block.text for block in result.content if getattr(block, "type", None) == "text"
        ]
        raw_text = "\n".join(text_chunks)
        try:
            parsed: Any = json.loads(raw_text)
        except json.JSONDecodeError:
            parsed = raw_text

        return {
            "namespaced_tool": route.namespaced_name,
            "target_server": route.server_name,
            "transport": route.transport,
            "original_tool": route.original_name,
            "arguments": args,
            "elapsed_ms": elapsed_ms,
            "is_error": bool(result.is_error),
            "result": parsed,
        }

    async def close(self) -> None:
        await self.stack.aclose()


async def run_cli_demo() -> None:
    router = MultiServerMCPRouter()
    try:
        await router.connect_all()

        print("=== CONNECTED MCP SERVERS ===")
        for meta in router.servers_meta.values():
            print(
                f"  - {meta['name']:<8} | {meta['transport']:<15} | "
                f"{meta['tool_count']} tools | {meta['endpoint']}"
            )

        print("\n=== COLLISION DETECTION ===")
        if router.collisions:
            for raw_name, owners in router.collisions.items():
                resolved = ", ".join(f"{o}__{raw_name}" for o in owners)
                print(
                    f"  ! Collision on '{raw_name}' across {owners} -> namespaced as: {resolved}"
                )
        else:
            print("  No tool-name collisions detected.")

        print("\n=== UNIFIED NAMESPACED TOOL REGISTRY ===")
        for name, route in router.registry.items():
            print(
                f"  {name:<26} -> server={route.server_name:<7} "
                f"transport={route.transport:<15} original={route.original_name}"
            )

        print("\n=== LIVE MULTI-SERVER ROUTED TOOL CALLS ===")
        demo_calls = [
            ("ops__get_status", {"service": "payments-api"}),
            ("deploy__get_status", {"service": "payments-api"}),
            ("ops__list_incidents", {"severity": "high"}),
            (
                "deploy__approve_release",
                {
                    "service": "payments-api",
                    "version": "v2.15.0-rc2",
                    "approver": "emmanuel-corels",
                },
            ),
        ]
        for tool_name, args in demo_calls:
            trace = await router.call_tool(tool_name, args)
            print(
                f"\n[ROUTE] {trace['namespaced_tool']} -> "
                f"{trace['target_server']} ({trace['transport']}) :: "
                f"{trace['original_tool']} [{trace['elapsed_ms']} ms]"
            )
            print(json.dumps(trace["result"], indent=2))
    finally:
        await router.close()


if __name__ == "__main__":
    asyncio.run(run_cli_demo())
