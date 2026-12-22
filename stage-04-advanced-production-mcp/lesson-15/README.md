# Lesson 15: Connecting Your Custom MCP Servers to Real Hosts (Cursor, Claude Desktop & Custom CLI Agents)

This hands-on lab demonstrates how to build **one custom MCP server** (`servers/workspace_ops_server.py`) and connect it cleanly to **three real MCP hosts** without rewriting a single line of server code:

1. **Cursor (`.cursor/mcp.json`)** — Project-scoped or global configuration supporting both **STDIO** (`command` / `args` / `env`) and **Streamable HTTP** (`url`).
2. **Claude Desktop (`claude_desktop_config.json`)** — Desktop GUI host configuration with absolute binary paths (`which uv`) to prevent `ENOENT` errors when GUI apps do not inherit your shell `PATH`.
   - **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
   - **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
   - **Linux:** `~/.config/Claude/claude_desktop_config.json`
3. **Custom CLI Agent Host (`agent/cli_host.py`)** — Parses `.cursor/mcp.json` or `claude_desktop_config.json` directly, runs host-readiness validation checks (`doctor`), and executes live MCP tool calls.
4. **MCP Host Config Studio & Validator (`ui/host_config_studio.py`)** — Local web UI on `http://127.0.0.1:8015` to inspect configs, run live readiness checks, and test JSON-RPC tool calls interactively.

## Quick Start

```bash
uv sync

# 1. Validate Cursor and Claude Desktop configs
uv run python agent/cli_host.py doctor --config .cursor/mcp.json
uv run python agent/cli_host.py doctor --config configs/claude_desktop_config.json

# 2. Connect via STDIO using .cursor/mcp.json directly
uv run python agent/cli_host.py connect --config .cursor/mcp.json --server workspace-ops-stdio --tool search_runbooks --args '{"query": "ENOENT"}'

# 3. Start Streamable HTTP server on port 3015 and connect over HTTP
uv run python servers/workspace_ops_server.py --transport streamable-http --port 3015 &
uv run python agent/cli_host.py connect --config .cursor/mcp.json --server workspace-ops-http --tool check_service_health --args '{"service_name": "mcp-proxy"}'

# 4. Launch MCP Host Config Studio UI on http://127.0.0.1:8015
uv run python ui/host_config_studio.py
```

Taught by **Emmanuel Corels** at **Emmanuel Corels Academy**.
