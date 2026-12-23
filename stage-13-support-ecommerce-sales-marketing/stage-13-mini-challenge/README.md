# Stage 13 Mini-Challenge — Unified Revenue & Customer-Ops Guardrail Hub

Congratulations on completing **Stage 13 (Lessons 49–52)** of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels** (**Emmanuel Corels Academy**)!

Across Stage 13, you built four production MCP agents:
- **Lesson 49 — SupportShield** (Customer Support & Refund Escalation, Port 8049)
- **Lesson 50 — CartPilot** (E-Commerce Order Fulfillment & Inventory, Port 8050)
- **Lesson 51 — DealPulse** (B2B Sales Pipeline & Proposal Approval, Port 8051)
- **Lesson 52 — CampaignPulse** (Multi-Channel Marketing & Brand Compliance, Port 8052)

## Your Challenge
Open `challenge/revenue_ops_challenge.py` and implement the four TODO functions that enforce one unified revenue-ops safety contract across Support, Commerce, Sales, and Marketing:
1. `guard_support_refund(amount_usd, ticket_verified, supervisor_token)`
2. `guard_commerce_shipment(qty, stock_on_hand, fraud_score)`
3. `guard_sales_discount(discount_pct, bant_score, vp_token)`
4. `guard_marketing_launch(daily_budget_usd, eu_unconsented, idempotency_key, cmo_token, registry)`

Run tests on the starter (expected to fail until you fill the TODOs):
```bash
pytest challenge/test_challenge.py -v
```

Compare with the reference solution:
```bash
pytest solution/test_solution.py -v
```
