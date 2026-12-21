#!/usr/bin/env bash
# Lesson 4: LLM Mechanics for AI Agents — Exact Lab Commands
# Agentic AI Engineer: The Complete AI Agents & MCP Course (Emmanuel Corels Academy)

set -euo pipefail

# 1. Inspect project files and install dependencies with uv
ls -la
uv sync

# 2. Lab 1: Measure subword tokens and context-window turn budget
uv run python token_budget.py

# 3. Lab 2: Compare vague user-only prompt vs. 4-part System-Prompt Contract
uv run python system_prompt_contract.py

# 4. Lab 3: Enforce strict JSON Schema outputs & catch Pydantic ValidationError
uv run python structured_outputs.py
