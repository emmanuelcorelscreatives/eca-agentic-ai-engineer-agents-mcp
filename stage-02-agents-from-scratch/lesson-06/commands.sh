#!/usr/bin/env bash
# Lesson 6: Building a Complete ReAct Agent in Pure Python (No Frameworks)
# Emmanuel Corels Academy — Agentic AI Engineer Course

# 1. Install dependencies with uv
uv sync

# 2. Inspect the pure Python ReAct loop
nl -ba react_agent.py | sed -n '1,120p'
nl -ba react_agent.py | sed -n '121,235p'

# 3. Run the live ReAct agent (Reason -> Act -> Observe -> Self-Correct)
uv run python react_agent.py

# 4. Launch the live browser ReAct Agent Loop Visualizer GUI (http://127.0.0.1:8766)
uv run python react_dashboard_gui.py
