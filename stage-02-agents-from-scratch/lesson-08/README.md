# Lesson 8: Production Loop Resilience — Retries, Timeouts, Max-Step Budgets, Streaming & Terminal Telemetry

Course: **Agentic AI Engineer: The Complete AI Agents & MCP Course** (Stage 2: Building AI Agents from Scratch — No Frameworks)  
Instructor: **Emmanuel Corels** — Emmanuel Corels Academy

## What You Build in This Lab
1. **Exponential Backoff Retries** — automatically recovers from transient HTTP 503 errors with 0.40s and 0.80s backoff delays.
2. **Strict Per-Call Timeouts (1.5s)** — catches hung downstream APIs before they freeze your agent loop.
3. **Structured Error Payloads + Graceful Fallback** — returns machine-readable JSON errors with a fallback_hint so the LLM pivots cleanly to get_cached_pricing.
4. **Max-Step (MAX_STEPS = 6) & Wall-Clock (30s) Budgets** — stops runaway agent loops deterministically.
5. **Token Streaming (stream=True) & Live Telemetry** — streams the final quote token-by-token while logging every retry, timeout, fallback, and latency metric to telemetry_events.jsonl and the browser dashboard.

## Quickstart
export XAI_API_KEY="YOUR_API_KEY_HERE"
uv sync
uv run python resilience_dashboard_gui.py &
uv run python resilient_agent.py --test-resilience
uv run python resilient_agent.py
Open http://127.0.0.1:8777 in your browser to inspect the live Resilience & Retry Telemetry Dashboard.
