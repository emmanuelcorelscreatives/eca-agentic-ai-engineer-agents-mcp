# Lesson 29: Headless Browser & Web-Automation Agents with Playwright + MCP

Part of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels Academy** (Stage 8: Browser, Document & Sandbox Agents).

## What You Build
- **Acme Ops Portal & Playwright MCP Inspector (`ops_portal_app.py`)**: Local FastAPI app on `http://127.0.0.1:8029` hosting a JS-rendered operations ticket dashboard (`/`) and a live Playwright + MCP Inspector UI (`/inspector`).
- **Playwright FastMCP Server (`browser_mcp_server.py`)**: Exposes 4 real browser tools over MCP stdio transport:
  1. `browser_navigate(url)` — guarded by a strict URL allowlist & SSRF gate (`BLOCKED_SSRF_POLICY`).
  2. `browser_extract_table(selector)` — structured JSON extraction from JS-rendered DOM tables.
  3. `browser_fill_and_submit(...)` — resilient `data-testid` locators + `data-danger="true"` destructive-action guardrail (`BLOCKED_DESTRUCTIVE_ACTION`).
  4. `browser_capture_proof(name)` — verified headless Chromium PNG screenshot artifact with SHA-256 hash.
- **Browser Agent Runner (`run_browser_agent.py`)**: Connects over real MCP stdio transport to triage P1 ticket `OPS-409`, capture proof, and test SSRF & destructive-action guardrails.
- **Automated Verification Suite (`tests/test_playwright_mcp.py`)**: 8 deterministic `pytest` tests.

## Quickstart
```bash
uv venv .venv
source .venv/bin/activate
uv pip install playwright mcp fastapi uvicorn httpx pytest

# Terminal 1: start the local Acme Ops Portal & Inspector
uvicorn ops_portal_app:app --host 127.0.0.1 --port 8029

# Terminal 2: run the Playwright + MCP browser agent
python run_browser_agent.py

# Run the automated pytest verification suite
pytest -v tests/test_playwright_mcp.py
```
