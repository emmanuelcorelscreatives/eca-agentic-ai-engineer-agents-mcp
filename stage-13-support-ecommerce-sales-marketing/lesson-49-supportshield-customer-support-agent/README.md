# Lesson 49: SupportShield — Omnichannel Customer Support & Refund/RMA Policy MCP Agent

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course (Stage 13, Lesson 49)  
**Instructor:** Emmanuel Corels — Emmanuel Corels Academy  
**Port:** `8049`

## Everyday Mental Picture
Think of **SupportShield** as a **Department Store Returns Desk** equipped with:
1. **Receipt Scanner & Printed Policy Ledger** (`verify_order_and_policy`) — verifies order delivery, 30-day return window, SHA-256 policy hash, and neutralizes prompt injection.
2. **Fraud & Chargeback Freeze Desk** (`screen_return_fraud_and_chargeback`) — blocks double-loss payouts on active bank chargebacks (`POL-RMA-03`), blocks card-swap attempts (`POL-RMA-04`), and flags serial returners (`POL-RMA-05`).
3. **Policy-Cited Resolution Planner** (`generate_rma_or_resolution_plan`) — auto-issues standard RMAs under `$150.00` on clean accounts and routes high-value or fraud-flagged cases to human review.
4. **Register Lock & Floor Manager Override Key** (`execute_refund_action_gate`) — enforces idempotency keys (zero duplicate refunds), requires a verified `SUP-APPROVE-*` Manager HITL token for overrides / refunds `>= $150.00`, and emits a 16-character SHA-256 audit receipt.

## Quickstart
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install fastmcp fastapi uvicorn pytest httpx

# 1. Failure-First Demo
python3 naive_support_bot.py

# 2. Full 4-Tool SupportShield MCP Pipeline
python3 run_supportshield_pipeline.py

# 3. Live FastAPI Web Workbench (http://127.0.0.1:8049)
uvicorn supportshield_workbench:app --host 127.0.0.1 --port 8049

# 4. Run 10-Test Deterministic Pytest Suite
pytest -v
```
