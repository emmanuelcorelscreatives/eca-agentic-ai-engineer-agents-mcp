# Lesson 14: Building a Custom Multi-Server MCP Client (Dynamic Tool Discovery & Routing)

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course
**Stage:** Stage 4 — Advanced & Production MCP Engineering
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)

## What You Will Build

One custom Python MCP Client (MultiServerMCPRouter) using AsyncExitStack and mcp.ClientSession that connects simultaneously to two distinct MCP servers over two different transports:

1. ops (Local STDIO) — servers/ops_stdio_server.py exposing get_status and list_incidents
2. deploy (Streamable HTTP on http://127.0.0.1:3014/mcp) — servers/deploy_http_server.py exposing get_status and approve_release

Both servers deliberately expose a colliding tool named get_status. The router detects the collision, namespaces every tool as <server>__<tool> (ops__get_status vs. deploy__get_status), maintains a unified routing registry, and routes calls cleanly across both transports.

## Quickstart

```bash
# 1. Install dependencies
uv sync

# 2. Terminal 1 — Start the Streamable HTTP MCP server on port 3014
uv run python servers/deploy_http_server.py

# 3. Terminal 2 — Run the multi-server CLI router client
uv run python client/router_client.py

# 4. Launch the local Multi-Server MCP Router Console web UI on http://127.0.0.1:8014
uv run python ui/router_dashboard.py
```
