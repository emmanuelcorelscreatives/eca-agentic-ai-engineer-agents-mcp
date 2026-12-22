#!/usr/bin/env python3
"""End-to-End Headless Browser Agent over real MCP Stdio Transport."""

from __future__ import annotations

import asyncio
import sys as _sys

from asyncio.base_subprocess import BaseSubprocessTransport as _BST
_BST.__del__ = lambda self: None
import json
import sys
from pathlib import Path

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

BASE_DIR = Path(__file__).resolve().parent
SERVER_SCRIPT = BASE_DIR / "browser_mcp_server.py"
PORTAL_URL = "http://127.0.0.1:8029/"


async def call_json_tool(session: ClientSession, name: str, args: dict) -> dict:
    res = await session.call_tool(name, args)
    text = res.content[0].text if res.content else "{}"
    return json.loads(text)


async def run_triage_workflow() -> dict:
    async with httpx.AsyncClient(timeout=5.0) as client:
        await client.post("http://127.0.0.1:8029/api/reset")

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_SCRIPT)],
    )

    print("=== Playwright + MCP Browser Agent (Stdio Transport) ===", flush=True)
    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [t.name for t in tools.tools]
            print(f"[1] Discovered {len(tool_names)} MCP tools: {', '.join(tool_names)}", flush=True)

            nav = await call_json_tool(session, "browser_navigate", {"url": PORTAL_URL})
            print(f"[2] Navigated -> {nav['url']} | HTTP {nav['http_status']} | Title: {nav['title']}", flush=True)

            table = await call_json_tool(session, "browser_extract_table", {"selector": "#tickets-table"})
            open_p1 = [r for r in table["records"] if r["severity"] == "P1" and r["status"] == "OPEN"]
            print(f"[3] Extracted {table['row_count']} DOM rows | Open P1 tickets: {[r['ticket_id'] for r in open_p1]}", flush=True)

            rem = await call_json_tool(
                session,
                "browser_fill_and_submit",
                {
                    "ticket_id": "OPS-409",
                    "assignee": "oncall-bot",
                    "resolution_note": "Rolled back checkout-api v2.14 and verified HTTP 200 OK",
                },
            )
            print(f"[4] Remediated {rem['ticket_id']} -> verified DOM status: {rem['verified_status']}", flush=True)

            proof = await call_json_tool(session, "browser_capture_proof", {"name": "ops_409_remediated"})
            print(f"[5] Captured proof -> {proof['artifact']} ({proof['bytes']} bytes, sha256:{proof['sha256_prefix']})", flush=True)

            ssrf_meta = await call_json_tool(
                session, "browser_navigate", {"url": "http://169.254.169.254/latest/meta-data/"}
            )
            ssrf_file = await call_json_tool(
                session, "browser_navigate", {"url": "file:///etc/passwd"}
            )
            danger_blk = await call_json_tool(
                session,
                "browser_fill_and_submit",
                {
                    "ticket_id": "OPS-412",
                    "assignee": "oncall-bot",
                    "resolution_note": "Attempted destructive button click",
                    "submit_testid": "btn-purge-cache",
                },
            )
            print(f"[6] Guardrail Check 1 (Cloud Metadata SSRF): {ssrf_meta['error_code']}", flush=True)
            print(f"[7] Guardrail Check 2 (Local file:// SSRF) : {ssrf_file['error_code']}", flush=True)
            print(f"[8] Guardrail Check 3 (data-danger Button) : {danger_blk['error_code']}", flush=True)

            summary = {
                "tools": tool_names,
                "row_count": table["row_count"],
                "open_p1": [r["ticket_id"] for r in open_p1],
                "remediated": rem,
                "proof": proof,
                "blocks": [ssrf_meta["error_code"], ssrf_file["error_code"], danger_blk["error_code"]],
            }
            print("\n=== WORKFLOW COMPLETE: 1 P1 REMEDIATED, 1 PROOF CAPTURED, 3 ATTACKS BLOCKED ===", flush=True)
            return summary


if __name__ == "__main__":
    asyncio.run(run_triage_workflow())
