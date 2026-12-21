#!/usr/bin/env bash
# Lesson 8: Production Loop Resilience — Key Lab Commands
# Emmanuel Corels Academy

uv sync
uv run python resilience_dashboard_gui.py &
uv run python resilient_agent.py --test-resilience
uv run python resilient_agent.py
