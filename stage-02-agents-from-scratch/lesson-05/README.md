# Lesson 5: Function & Tool Calling Under the Hood — Schemas, Dispatchers & Live Inspector GUI

Part of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels Academy**.

## What You Build in Lesson 5
1. **tool_calling_basics.py** — Pure Python 4-step tool-calling handshake using the OpenAI Python SDK pointed at xAI Grok (`grok-4.20-0309-non-reasoning`), defining two clean local functions (`get_service_health`, `estimate_monthly_cost`), an explicit `TOOL_REGISTRY` allowlist dispatcher, and strict JSON Schema definitions (`additionalProperties: false`).
2. **inspector_gui.py** — Interactive browser-based **Tool-Call Inspector** served locally at `http://127.0.0.1:8765` with a **Tool Schema Explorer** and a **Live Handshake Playground** to step visually through all 4 JSON stages.

## Quick Start
```bash
cp .env.example .env
# Add your XAI_API_KEY inside .env (never commit .env)
uv sync
uv run python tool_calling_basics.py
uv run python inspector_gui.py
# Open http://127.0.0.1:8765 in your browser
```

Emmanuel Corels — Emmanuel Corels Academy (https://www.emmanuelcorels.com)
