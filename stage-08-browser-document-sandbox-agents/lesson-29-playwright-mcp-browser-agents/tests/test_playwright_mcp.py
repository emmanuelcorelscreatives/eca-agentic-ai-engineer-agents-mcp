#!/usr/bin/env python3
"""Deterministic pytest suite for Lesson 29: Playwright + MCP Browser Agents."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from browser_mcp_server import validate_url  # noqa: E402

PORTAL_URL = "http://127.0.0.1:8029/"


@pytest.fixture(scope="module", autouse=True)
def live_ops_portal():
    """Ensure Acme Ops Portal is reachable on 127.0.0.1:8029 for the test module."""
    proc = None
    try:
        r = httpx.get(f"{PORTAL_URL}api/tickets", timeout=1.5)
        already_up = r.status_code == 200
    except Exception:
        already_up = False

    if not already_up:
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "ops_portal_app:app", "--host", "127.0.0.1", "--port", "8029"],
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(40):
            try:
                if httpx.get(f"{PORTAL_URL}api/tickets", timeout=1.0).status_code == 200:
                    break
            except Exception:
                time.sleep(0.2)

    httpx.post(f"{PORTAL_URL}api/reset", timeout=3.0)
    yield
    if proc is not None:
        proc.terminate()
        proc.wait(timeout=5)


def test_allowlist_permits_ops_portal():
    ok, reason = validate_url("http://127.0.0.1:8029/")
    assert ok is True
    assert reason == "ALLOWED"


def test_ssrf_blocks_cloud_metadata():
    ok, reason = validate_url("http://169.254.169.254/latest/meta-data/")
    assert ok is False
    assert "outside allowlist" in reason


def test_ssrf_blocks_file_scheme_and_external_host():
    ok_file, _ = validate_url("file:///etc/passwd")
    ok_ext, _ = validate_url("https://evil.example.com/exfil")
    assert ok_file is False
    assert ok_ext is False


def test_mcp_stdio_end_to_end_discovery_and_extraction():
    async def _run():
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "browser_mcp_server.py")])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                tools = [t.name for t in (await session.list_tools()).tools]
                assert set(tools) == {
                    "browser_navigate",
                    "browser_extract_table",
                    "browser_fill_and_submit",
                    "browser_capture_proof",
                }
                nav = json.loads((await session.call_tool("browser_navigate", {"url": PORTAL_URL})).content[0].text)
                assert nav["ok"] is True
                assert nav["http_status"] == 200

                tbl = json.loads((await session.call_tool("browser_extract_table", {"selector": "#tickets-table"})).content[0].text)
                assert tbl["ok"] is True
                assert tbl["row_count"] == 4
                open_p1 = [row["ticket_id"] for row in tbl["records"] if row["severity"] == "P1" and row["status"] == "OPEN"]
                assert open_p1 == ["OPS-409", "OPS-412"]

    asyncio.run(_run())


def test_mcp_remediation_mutates_dom_and_captures_proof():
    async def _run():
        httpx.post(f"{PORTAL_URL}api/reset", timeout=3.0)
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "browser_mcp_server.py")])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                await session.call_tool("browser_navigate", {"url": PORTAL_URL})
                rem = json.loads(
                    (
                        await session.call_tool(
                            "browser_fill_and_submit",
                            {
                                "ticket_id": "OPS-409",
                                "assignee": "oncall-bot",
                                "resolution_note": "Rolled back checkout-api v2.14",
                            },
                        )
                    ).content[0].text
                )
                assert rem["ok"] is True
                assert rem["verified_status"] == "RESOLVED"

                proof = json.loads((await session.call_tool("browser_capture_proof", {"name": "pytest_proof"})).content[0].text)
                assert proof["ok"] is True
                assert proof["bytes"] > 10000
                assert (ROOT / proof["artifact"]).exists()

    asyncio.run(_run())


def test_mcp_blocks_ssrf_over_stdio():
    async def _run():
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "browser_mcp_server.py")])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                blk1 = json.loads(
                    (await session.call_tool("browser_navigate", {"url": "http://169.254.169.254/latest/meta-data/"})).content[0].text
                )
                blk2 = json.loads(
                    (await session.call_tool("browser_navigate", {"url": "file:///etc/passwd"})).content[0].text
                )
                assert blk1["error_code"] == "BLOCKED_SSRF_POLICY"
                assert blk2["error_code"] == "BLOCKED_SSRF_POLICY"

    asyncio.run(_run())


def test_mcp_blocks_destructive_selector():
    async def _run():
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "browser_mcp_server.py")])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                await session.call_tool("browser_navigate", {"url": PORTAL_URL})
                blk = json.loads(
                    (
                        await session.call_tool(
                            "browser_fill_and_submit",
                            {
                                "ticket_id": "OPS-412",
                                "assignee": "oncall-bot",
                                "resolution_note": "Blocked destructive click",
                                "submit_testid": "btn-purge-cache",
                            },
                        )
                    ).content[0].text
                )
                assert blk["ok"] is False
                assert blk["error_code"] == "BLOCKED_DESTRUCTIVE_ACTION"

    asyncio.run(_run())


def test_inspector_records_allowed_and_blocked_traces():
    traces = httpx.get(f"{PORTAL_URL}api/traces", timeout=3.0).json()
    assert traces["summary"]["total_calls"] >= 4
    assert traces["summary"]["allowed_calls"] >= 2
    assert traces["summary"]["blocked_calls"] >= 2
