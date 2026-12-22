# Lesson 38: PhishLens — Phishing Email & Suspicious URL Investigation MCP Server + Automated SOC Triage Agent

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Stage 10 (Lesson 2 of 4):** Industry Track 2 — Cybersecurity & SOC Operations Agents  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)

## Overview
`PhishLens` is a deterministic 4-tool Model Context Protocol (MCP) server over `stdio`, paired with an automated SOC phishing triage agent and a live FastAPI Phishing Investigation Workbench on `http://127.0.0.1:8038`.

### Included Files
- `mcp_phishing_server.py` — 4-tool MCP server (`parse_email_headers`, `inspect_suspicious_urls`, `analyze_attachment_payload`, `stage_phishing_disposition`) + `reset_phish_env()`
- `naive_phish_check.py` — Failure-first demo showing how keyword + SPF-only filters trigger both a false positive (`EML-308-A`) and a $240,000 BEC false negative (`EML-308-B`)
- `phish_lens_agent.py` — Automated MCP stdio triage agent investigating `MAIL-BATCH-308`
- `phish_lens_workbench.py` — Live dark-mode FastAPI SOC Phishing Investigation Workbench on port `8038`
- `tests/test_phish_lens.py` — Deterministic 8-test Pytest verification suite

## Quickstart Commands
```bash
uv sync
uv run python -c "from mcp_phishing_server import reset_phish_env; print(reset_phish_env())"
uv run python naive_phish_check.py
uv run python phish_lens_agent.py --reset
uv run uvicorn phish_lens_workbench:app --host 127.0.0.1 --port 8038
uv run pytest tests/ -v
```
