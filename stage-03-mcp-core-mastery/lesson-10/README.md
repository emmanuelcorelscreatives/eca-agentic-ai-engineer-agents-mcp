# Lesson 10: Building Your First Python MCP Server (FastMCP) — Emmanuel Corels Academy

## Quickstart
1. Initialize your project and install the Python MCP SDK (v1.x for FastMCP):
   uv init --name ops-mcp-server --no-readme
   uv add "mcp<2"

2. Run the official Python MCP client over STDIO against server.py:
   uv run python client.py

3. Launch the interactive FastMCP Live Tool Explorer browser GUI on port 8795:
   uv run python tool_explorer_gui.py
   Open http://127.0.0.1:8795 in your browser.

## Included Files
- server.py — FastMCP server exposing check_disk_usage, inspect_log_errors, and calculate_sla_uptime
- client.py — Official mcp.ClientSession STDIO test client covering tools/list, tools/call, and error handling
- sample_app.log — Sample 12-line application log for inspect_log_errors
- tool_explorer_gui.py — Local browser Tool Explorer inspecting auto-generated JSON Schemas and invoking tools live
- pyproject.toml — uv project manifest pinning mcp<2
