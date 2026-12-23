# Lesson 57: StreamCore — Production Agent Backend (FastAPI, Async SSE, Auth & Session Persistence)

**Stage 15 — Production Deployment & Capstone** | **Emmanuel Corels Academy**

## What You Build
- **Async Server-Sent Events (SSE) Streaming** with FastAPI `StreamingResponse`, `X-Accel-Buffering: no`, and `Last-Event-ID` reconnect replay
- **HMAC-SHA256 Tenant Authentication** (`401 Unauthorized` on invalid/expired tokens, `403 Forbidden` on cross-tenant hijack)
- **Per-Tenant Token-Bucket Rate Limiter** (`429 Too Many Requests` with `Retry-After`)
- **SQLite WAL Session Persistence** with tamper-evident SHA-256 checkpoint receipts that survive full server restarts
- **4 FastMCP Tools** (`issue_tenant_token`, `create_or_resume_session`, `stream_agent_turn`, `audit_session_checkpoint`)
- **Live FastAPI Workbench** on `http://127.0.0.1:8057`

## Quickstart
```bash
python3 naive_blocking_api.py
python3 streamcore_demo.py
pytest -v test_streamcore.py
python3 streamcore_workbench.py
```
