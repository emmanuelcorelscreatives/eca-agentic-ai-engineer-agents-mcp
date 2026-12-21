"""Lesson 10: Official MCP Python Client testing ops-mcp-server over STDIO."""

import asyncio
import json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    server_params = StdioServerParameters(
        command="uv",
        args=["run", "python", "server.py"],
    )
    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            init = await session.initialize()
            print(f"Connected to: {init.serverInfo.name} (protocol {init.protocolVersion})")

            tools_resp = await session.list_tools()
            print(f"Discovered {len(tools_resp.tools)} tools:")
            for tool in tools_resp.tools:
                props = list(tool.inputSchema.get("properties", {}).keys())
                req = tool.inputSchema.get("required", [])
                print(f"  - {tool.name} | args={props} | required={req}")

            calls = [
                ("check_disk_usage", {"path": "/workspace"}),
                ("inspect_log_errors", {"log_file": "sample_app.log", "severity": "ERROR"}),
                ("calculate_sla_uptime", {"downtime_minutes": 18.5, "period_days": 30}),
                ("calculate_sla_uptime", {"downtime_minutes": -5, "period_days": 30}),
            ]
            for name, args in calls:
                print(f"\n>>> tools/call: {name}({json.dumps(args)})")
                result = await session.call_tool(name, arguments=args)
                raw = result.content[0].text if result.content else ""
                try:
                    data = json.loads(raw)
                    if "matches" in data:
                        lines = [m["line"] for m in data["matches"]]
                        summary = {k: v for k, v in data.items() if k != "matches"}
                        summary["matching_lines"] = lines
                        print(f"isError={result.isError} | {json.dumps(summary)}")
                    else:
                        print(f"isError={result.isError} | {json.dumps(data)}")
                except Exception:
                    print(f"isError={result.isError} | {raw}")


if __name__ == "__main__":
    asyncio.run(main())
