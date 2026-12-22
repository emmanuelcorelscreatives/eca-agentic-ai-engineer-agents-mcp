# Lesson 16: Production Remote MCP Servers (OAuth/Bearer Auth, Scoped Permissions, Rate Limiting & Docker)

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)  
**Stage:** Stage 4: Advanced & Production MCP Engineering (Lesson 4 of 4 — Stage 4 Finale)

## What You Build
A hardened Streamable HTTP remote MCP server (`prod-remote-mcp-server`) with four production security layers:

1. **OAuth 2.1 / Bearer Token Authentication (`src/auth.py`):**
   - Rejects unauthenticated calls with `HTTP 401 Unauthorized` + `WWW-Authenticate: Bearer` header.
   - Exposes `GET /.well-known/oauth-protected-resource` (RFC 9728 / MCP Authorization discovery).
2. **Scoped Tool Permissions (`src/server.py`):**
   - `get_deployment_status` requires `mcp:read`.
   - `trigger_rollback` requires `mcp:write` and returns `HTTP 403 Forbidden` (`insufficient_scope`) when called with a read-only token.
3. **Per-Token Sliding-Window Rate Limiting (`src/rate_limit.py`):**
   - Limits each authenticated subject to `5 requests / 60s` and returns `HTTP 429 Too Many Requests` with `X-RateLimit-Remaining` and `Retry-After`.
4. **Hardened Containerization (`Dockerfile`, `docker-compose.yml`, `.dockerignore`):**
   - Pinned `python:3.12-slim`, non-root `USER mcpuser`, `HEALTHCHECK` on `/healthz`, `read_only: true`, `cap_drop: [ALL]`, and runtime-injected `MCP_SIGNING_SECRET`.

## Quick Start (Local)
```bash
uv sync
uv run uvicorn src.server:app --host 127.0.0.1 --port 3016
```

In a second terminal:
```bash
uv run python scripts/verify_security.py
uv run python scripts/validate_container.py
```

Open the interactive **Production MCP Security & Rate-Limit Console** at:
`http://127.0.0.1:3016/console`

## Run with Docker Compose (on any Docker host)
```bash
cp .env.example .env
# Edit .env and set a strong MCP_SIGNING_SECRET
docker compose up --build -d
```
