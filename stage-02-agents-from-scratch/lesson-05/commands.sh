#!/usr/bin/env bash
set -euo pipefail

# 1. Install dependencies with uv
uv sync

# 2. Run the 4-step tool-calling handshake on the CLI
uv run python tool_calling_basics.py

# 3. Launch the interactive browser Tool-Call Inspector GUI on http://127.0.0.1:8765
uv run python inspector_gui.py
