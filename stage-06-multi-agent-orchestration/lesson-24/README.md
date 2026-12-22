# Lesson 24 — Multi-Agent MCP Architecture: Shared & Scoped MCP Servers

**Agentic AI Engineer: The Complete AI Agents & MCP Course**  
**By Emmanuel Corels — Emmanuel Corels Academy**

## Architecture Overview
- `servers/shared_kb_mcp.py` — Shared read-only FastMCP server (`search_runbooks`, `get_service_slo`) mounted by all three agents.
- `servers/telemetry_ro_mcp.py` — Scoped read-only telemetry FastMCP server (`query_metrics`, `fetch_error_logs`) mounted ONLY by `InvestigatorAgent`.
- `servers/ops_write_mcp.py` — Privileged write FastMCP server (`restart_worker_pool`, `apply_rate_limit`, `rollback_release`) mounted ONLY by `RemediatorAgent` with HMAC-SHA256 `ops:write` capability tokens + `APR-*` approval enforcement.
- `src/mcp_broker.py` — Policy-enforced `ScopedMCPBroker` managing least-privilege stdio MCP sessions and correlation-ID audit logs.
- `src/agents.py` & `src/demo.py` — Three role-scoped agents and CLI workflow runner (including `--test-breach` security proof).
- `ui/mcp_arch_studio.py` — FastAPI interactive Permission Matrix & Live MCP JSON-RPC Audit Stream on `http://127.0.0.1:8024`.

## Quick Start
```bash
uv sync
uv run python src/demo.py
uv run python src/demo.py --test-breach
uv run pytest -v
uv run uvicorn ui.mcp_arch_studio:app --host 127.0.0.1 --port 8024
```
