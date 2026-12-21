#!/usr/bin/env bash
set -euo pipefail

# Lesson 9 — MCP Architecture & JSON-RPC 2.0 Wire Lab
# Emmanuel Corels Academy

# 1. Inspect project files
ls -la

# 2. Run the live STDIO MCP Host & Client wire trace
uv run python mcp_jsonrpc_client.py

# 3. Launch the interactive MCP Protocol & JSON-RPC 2.0 Live Wire Inspector GUI
uv run python mcp_wire_inspector_gui.py
# Open http://127.0.0.1:8789 in your browser
