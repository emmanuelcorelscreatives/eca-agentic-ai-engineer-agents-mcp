#!/usr/bin/env python3
"""Playwright + FastMCP Browser Automation Server with SSRF & Destructive-Action Guardrails."""

from __future__ import annotations

import hashlib
import logging

logging.getLogger("httpx").setLevel(logging.WARNING)
import json
import os
import re
import shutil
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
try:
    from mcp.server.mcpserver import MCPServer as FastMCP  # mcp >= 2.0
except ImportError:
    from mcp.server.fastmcp import FastMCP  # mcp 1.x
from playwright.async_api import Browser, Page, Playwright, async_playwright

BASE_DIR = Path(__file__).resolve().parent
PROOFS_DIR = BASE_DIR / "proofs"
PROOFS_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_ORIGIN = os.environ.get("ALLOWED_ORIGIN", "http://127.0.0.1:8029")
INSPECTOR_TRACE_URL = f"{ALLOWED_ORIGIN}/api/trace"
BLOCKED_TESTID_PATTERNS = ("purge", "delete", "drop", "destroy")

mcp = FastMCP("playwright-browser-agent")

_pw: Playwright | None = None
_browser: Browser | None = None
_page: Page | None = None


def validate_url(url: str) -> tuple[bool, str]:
    """Strict URL allowlist & SSRF guardrail: permits only ALLOWED_ORIGIN."""
    parsed = urlparse(url.strip())
    allowed = urlparse(ALLOWED_ORIGIN)
    if parsed.scheme not in ("http", "https"):
        return False, f"Disallowed scheme '{parsed.scheme or 'none'}' (only {allowed.scheme} allowed)"
    if parsed.hostname != allowed.hostname or parsed.port != allowed.port:
        return False, f"Host '{parsed.netloc}' is outside allowlist '{allowed.netloc}'"
    return True, "ALLOWED"


async def _record_trace(
    tool: str,
    policy_status: str,
    latency_ms: float,
    arguments: dict[str, Any],
    result: dict[str, Any],
) -> None:
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            await client.post(
                INSPECTOR_TRACE_URL,
                json={
                    "tool": tool,
                    "policy_status": policy_status,
                    "latency_ms": round(latency_ms, 2),
                    "arguments": arguments,
                    "result": result,
                },
            )
    except Exception:
        pass


async def _get_page() -> Page:
    global _pw, _browser, _page
    if _page is not None and not _page.is_closed():
        return _page
    _pw = await async_playwright().start()
    chrome_bin = (
        os.environ.get("PLAYWRIGHT_CHROMIUM_PATH")
        or shutil.which("google-chrome")
        or shutil.which("chromium")
        or shutil.which("chromium-browser")
    )
    launch_kwargs: dict[str, Any] = {
        "headless": True,
        "args": ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
    }
    if chrome_bin:
        launch_kwargs["executable_path"] = chrome_bin
    _browser = await _pw.chromium.launch(**launch_kwargs)
    context = await _browser.new_context(viewport={"width": 1440, "height": 900})
    _page = await context.new_page()
    return _page


@mcp.tool()
async def browser_navigate(url: str) -> str:
    """Navigate headless Chromium to an allowlisted URL with SSRF protection."""
    t0 = time.perf_counter()
    ok, reason = validate_url(url)
    if not ok:
        payload = {
            "ok": False,
            "error_code": "BLOCKED_SSRF_POLICY",
            "url": url,
            "reason": reason,
        }
        await _record_trace(
            "browser_navigate", "BLOCKED_SSRF_POLICY", (time.perf_counter() - t0) * 1000,
            {"url": url}, payload,
        )
        return json.dumps(payload)

    page = await _get_page()
    resp = await page.goto(url, wait_until="networkidle", timeout=15000)
    await page.wait_for_selector("#tickets-body tr", timeout=10000)
    title = await page.title()
    latency_ms = (time.perf_counter() - t0) * 1000
    payload = {
        "ok": True,
        "url": page.url,
        "title": title,
        "http_status": resp.status if resp else 200,
        "latency_ms": round(latency_ms, 2),
    }
    await _record_trace("browser_navigate", "ALLOWED", latency_ms, {"url": url}, payload)
    return json.dumps(payload)


@mcp.tool()
async def browser_extract_table(selector: str = "#tickets-table") -> str:
    """Extract structured JSON records from a JS-rendered DOM table."""
    t0 = time.perf_counter()
    page = await _get_page()
    await page.wait_for_selector(f"{selector} tbody tr", timeout=10000)
    records = await page.eval_on_selector_all(
        f"{selector} tbody tr",
        """rows => rows.map(tr => {
            const c = Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim());
            return {
                ticket_id: c[0] || '',
                severity: c[1] || '',
                service: c[2] || '',
                region: c[3] || '',
                status: c[4] || '',
                assignee: c[5] || '',
                summary: c[6] || '',
            };
        })""",
    )
    latency_ms = (time.perf_counter() - t0) * 1000
    payload = {
        "ok": True,
        "selector": selector,
        "row_count": len(records),
        "records": records,
    }
    await _record_trace(
        "browser_extract_table", "ALLOWED", latency_ms, {"selector": selector}, payload
    )
    return json.dumps(payload)


@mcp.tool()
async def browser_fill_and_submit(
    ticket_id: str,
    assignee: str,
    resolution_note: str,
    submit_testid: str = "btn-submit-remediation",
) -> str:
    """Fill remediation form via resilient data-testid locators, blocking destructive controls."""
    t0 = time.perf_counter()
    args = {
        "ticket_id": ticket_id,
        "assignee": assignee,
        "resolution_note": resolution_note,
        "submit_testid": submit_testid,
    }
    page = await _get_page()
    btn = page.get_by_test_id(submit_testid)
    is_danger_attr = await btn.get_attribute("data-danger") if await btn.count() > 0 else None
    if is_danger_attr == "true" or any(p in submit_testid.lower() for p in BLOCKED_TESTID_PATTERNS):
        payload = {
            "ok": False,
            "error_code": "BLOCKED_DESTRUCTIVE_ACTION",
            "submit_testid": submit_testid,
            "reason": f"Selector '{submit_testid}' carries data-danger=true or destructive pattern",
        }
        await _record_trace(
            "browser_fill_and_submit",
            "BLOCKED_DESTRUCTIVE_ACTION",
            (time.perf_counter() - t0) * 1000,
            args,
            payload,
        )
        return json.dumps(payload)

    await page.get_by_test_id("input-ticket-id").fill(ticket_id)
    await page.get_by_test_id("input-assignee").fill(assignee)
    await page.get_by_test_id("input-resolution-note").fill(resolution_note)
    await btn.click()

    status_locator = page.get_by_test_id(f"ticket-status-{ticket_id}")
    await page.wait_for_function(
        """(tid) => {
            const el = document.querySelector('[data-testid="ticket-status-' + tid + '"]');
            return el && el.textContent.trim() === 'RESOLVED';
        }""",
        arg=ticket_id,
        timeout=8000,
    )
    verified_status = (await status_locator.inner_text()).strip()
    banner_text = (await page.get_by_test_id("status-banner").inner_text()).strip()
    latency_ms = (time.perf_counter() - t0) * 1000
    payload = {
        "ok": True,
        "ticket_id": ticket_id,
        "verified_status": verified_status,
        "banner": banner_text,
        "latency_ms": round(latency_ms, 2),
    }
    await _record_trace("browser_fill_and_submit", "ALLOWED", latency_ms, args, payload)
    return json.dumps(payload)


@mcp.tool()
async def browser_capture_proof(name: str) -> str:
    """Capture a verified Playwright PNG screenshot artifact with SHA-256 audit hash."""
    t0 = time.perf_counter()
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", name).strip("_") or "proof"
    out_path = PROOFS_DIR / f"{safe_name}.png"
    page = await _get_page()
    raw = await page.screenshot(path=str(out_path), full_page=False)
    sha256 = hashlib.sha256(raw).hexdigest()[:16]
    latency_ms = (time.perf_counter() - t0) * 1000
    payload = {
        "ok": True,
        "artifact": f"proofs/{out_path.name}",
        "bytes": len(raw),
        "sha256_prefix": sha256,
        "latency_ms": round(latency_ms, 2),
    }
    await _record_trace("browser_capture_proof", "ALLOWED", latency_ms, {"name": name}, payload)
    return json.dumps(payload)


if __name__ == "__main__":
    mcp.run(transport="stdio")
