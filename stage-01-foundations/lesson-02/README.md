# Lesson 2: Clean From-Scratch Polyglot Agentic Lab

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — Emmanuel Corels Academy

This starter pack contains the exact clean, reproducible project files verified live in Lesson 2:
- `pyproject.toml` — uv Python 3.12 project manifest (`httpx`, `pydantic`)
- `hello_agent_env.py` — Verifies Python 3.12, `httpx`, and Pydantic `AgentToolSchema`
- `tsconfig.json` — Strict ES2022 / NodeNext TypeScript configuration for MCP servers
- `hello_mcp_env.ts` — Verifies Node.js LTS + typed MCP JSON-RPC 2.0 payload with `tsx`
- `.gitignore` & `.env.example` — Secret hygiene blocking `.env`, `.venv/`, and `node_modules/`
- `Dockerfile` & `docker-compose.yml` — Hardened production container blueprint using `uv sync --frozen`

## Quick Verification
```bash
uv sync
uv run python hello_agent_env.py
tsx hello_mcp_env.ts
```
