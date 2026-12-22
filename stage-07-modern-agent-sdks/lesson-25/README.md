# Lesson 25: OpenAI Agents SDK — Handoffs, Guardrails, Sessions & Native MCP Integration

Part of **Agentic AI Engineer: The Complete AI Agents & MCP Course** (Stage 7, Lesson 1) by **Emmanuel Corels Academy**.

## What You Build
A complete **Cloud Billing & Support Desk** powered by the real **`openai-agents`** Python SDK:
- **`servers/billing_mcp.py`** — Real MCP stdio server (`cloud-billing-mcp`) exposing `get_customer_account`, `list_recent_invoices`, and `calculate_refund_eligibility`.
- **`src/guardrails.py`** — Real `@input_guardrail` (`InputGuardrailTripwireTriggered`) blocking prompt injection and `@output_guardrail` (`OutputGuardrailTripwireTriggered`) blocking leaked internal tokens.
- **`src/desk_agents.py`** — Real `Agent`, `Runner.run`, `handoff`, `SQLiteSession`, and `MCPServerStdio` orchestration across `TriageAgent`, `BillingSpecialist`, and `TechSupportSpecialist`.
- **`src/local_model.py`** — Deterministic offline `agents.Model` subclass (`$0` API spend) with optional live OpenAI mode (`USE_LIVE_OPENAI=1` + `OPENAI_API_KEY`).
- **`ui/agents_sdk_studio.py`** — Interactive FastAPI **Agents SDK Trace & Guardrail Studio** on `http://127.0.0.1:8025`.
- **`tests/test_agents_sdk_mcp.py`** — 7 automated `pytest` verification tests.

## Quickstart
```bash
uv sync
uv run python src/demo.py
uv run python src/demo.py --test-guardrails
uv run pytest -v
uv run uvicorn ui.agents_sdk_studio:app --host 127.0.0.1 --port 8025
```

---
© Emmanuel Corels Academy · [www.emmanuelcorels.com](https://www.emmanuelcorels.com)
