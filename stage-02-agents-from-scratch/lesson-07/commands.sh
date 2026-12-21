#!/usr/bin/env bash
set -euo pipefail
uv sync
uv run python setup_ops_db.py
uv run python multi_tool_agent.py --test-guardrails
# In terminal 1:
# uv run python safety_inspector_gui.py
# In terminal 2:
# uv run python multi_tool_agent.py
