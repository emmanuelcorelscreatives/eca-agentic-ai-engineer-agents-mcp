# Lesson 32: Event-Driven & Scheduled Agents — Webhooks, Cron Triggers & Long-Running Background Workers

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)  
**Stage:** Stage 8 Finale — Browser, Document & Sandboxed Execution Agents

## Overview
**EventPulse** is a self-contained, production-grade event-driven and scheduled AI agent runtime demonstrating the five pillars of 24/7 autonomous agents:
1. **HMAC-SHA256 Webhook Gatekeeper** (`X-Hub-Signature-256`, constant-time `hmac.compare_digest`, `HTTP 401` on spoofed requests)
2. **Idempotent Durable Queue** (SQLite WAL mode + unique `idempotency_key` returning `HTTP 202` on new events and `HTTP 200 deduplicated` on retries)
3. **Cron Trigger Scheduler** (time-bucketed idempotent keys for scheduled agent runs such as `daily_health_digest`)
4. **Long-Running Background Worker** (atomic job claims, live worker heartbeats, and exponential-backoff retries)
5. **Dead-Letter Queue (DLQ) & One-Click Replay** + live **Event-Driven Agent Control Plane** web UI

## Quickstart
```bash
uv sync
uv run pytest -v
```

## Run the Live Control Plane & Test Webhooks
```bash
# Terminal 1: Start the EventPulse server & background worker on port 8032
uv run uvicorn webhook_server:app --host 127.0.0.1 --port 8032

# Terminal 2: Test forged signature (HTTP 401), valid signed webhook (HTTP 202), and duplicate retry (HTTP 200)
uv run python send_webhook.py --forge --key evt_forged_01
uv run python send_webhook.py --key evt_gh_issue_401
uv run python send_webhook.py --key evt_gh_issue_401

# Open the live browser dashboard at:
# http://127.0.0.1:8032/
```
