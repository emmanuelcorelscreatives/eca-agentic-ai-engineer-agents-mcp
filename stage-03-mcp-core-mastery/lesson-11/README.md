# Lesson 11: MCP Primitives Deep Dive — Resources, Resource Templates & Prompts

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — Emmanuel Corels Academy  
**Stage 3, Lecture 3**

## Files Included
- `server.py` — FastMCP server exposing a static Resource (`config://ops/environment`), a dynamic Resource Template (`runbook://{service}`), and a reusable Prompt (`incident_triage_prompt`).
- `client.py` — Official `mcp.ClientSession` STDIO client verifying `list_resources()`, `list_resource_templates()`, `read_resource()`, unknown-service error handling, `list_prompts()`, and `get_prompt()`.
- `primitives_explorer_gui.py` — Interactive local browser GUI (`http://127.0.0.1:8796`) connected live to `server.py` over STDIO.
- `pyproject.toml` — `uv` project manifest pinned to `mcp<2`.

## Quick Start
```bash
uv sync
uv run python client.py
uv run python primitives_explorer_gui.py
```
Then open `http://127.0.0.1:8796` in your browser.
