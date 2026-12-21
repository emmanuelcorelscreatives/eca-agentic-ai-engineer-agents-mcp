# Lesson 9 — MCP Architecture Explained: Hosts, Clients, Servers & JSON-RPC 2.0

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Stage 3:** Model Context Protocol (MCP) Core Mastery  
**Instructor:** Emmanuel Corels — Emmanuel Corels Academy

## What Is Inside This Lab
- `mcp_jsonrpc_server.py` — Zero-dependency Python MCP server speaking real JSON-RPC 2.0 over STDIO (`initialize`, `notifications/initialized`, `tools/list`, `tools/call`, `resources/list`, `prompts/list`, and `-32601` error handling).
- `mcp_jsonrpc_client.py` — Minimal MCP Host & Client that spawns the server over STDIO pipes and traces every wire frame with byte counts and latency.
- `mcp_wire_inspector_gui.py` — Local browser-based **MCP Protocol & JSON-RPC 2.0 Live Wire Inspector** at `http://127.0.0.1:8789`.
- `commands.sh` — Exact commands demonstrated in Lesson 9.

## Quick Start
```bash
uv run python mcp_jsonrpc_client.py
uv run python mcp_wire_inspector_gui.py
```
