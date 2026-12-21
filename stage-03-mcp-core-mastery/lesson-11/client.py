#!/usr/bin/env python3
"""Official mcp.ClientSession STDIO test for Resources, Templates & Prompts."""

import asyncio, json, sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError

SERVER = str(Path(__file__).with_name("server.py"))


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=[SERVER])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            res = await session.list_resources()
            print(f"[1] Static Resources ({len(res.resources)}): {res.resources[0].uri} ({res.resources[0].mimeType})")

            tmpls = await session.list_resource_templates()
            print(f"[2] Resource Templates ({len(tmpls.resourceTemplates)}): {tmpls.resourceTemplates[0].uriTemplate}")

            cfg = await session.read_resource("config://ops/environment")
            cfg_data = json.loads(cfg.contents[0].text)
            print(f"[3] Read config://ops/environment -> env={cfg_data['environment']}, clusters={cfg_data['cluster_count']}, slo={cfg_data['slo_target_pct']}%")

            rb = await session.read_resource("runbook://payments")
            rb_lines = rb.contents[0].text.splitlines()
            print(f"[4] Read runbook://payments -> {rb_lines[0]} | {rb_lines[1]}")
            print(f"    Step 1: {rb_lines[4]}")

            try:
                await session.read_resource("runbook://billing")
            except McpError as exc:
                print(f"[5] Read runbook://billing -> McpError: {exc}")

            prompts = await session.list_prompts()
            p0 = prompts.prompts[0]
            arg_names = [a.name for a in (p0.arguments or [])]
            print(f"[6] Prompts ({len(prompts.prompts)}): {p0.name}({', '.join(arg_names)})")

            rendered = await session.get_prompt(
                "incident_triage_prompt", {"service": "payments", "severity": "sev1"}
            )
            print(f"[7] get_prompt(payments, sev1) -> {len(rendered.messages)} messages:")
            for msg in rendered.messages:
                print(f"    [{msg.role}] {msg.content.text}")


if __name__ == "__main__":
    asyncio.run(main())
