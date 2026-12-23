# Lesson 51: DealPulse — B2B Sales Pipeline, CRM Lead Qualification & Proposal-Approval MCP Agent

Part of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels** (*Emmanuel Corels Academy*).

## What You Build
- **Failure-First Demo (`naive_sales_bot.py`):** Shows how an ungrounded AI sales assistant falls for a prospect email injection at quarter-end Friday 4:58 PM, skips BANT qualification on a 2-person shell company, grants a 68% discount plus Net-180 billing and unlimited custom SLAs, and locks in a **-$184,000** negative-margin deal.
- **4-Tool FastMCP Server (`dealpulse_agent.py`):**
  1. `qualify_lead_and_enrich_crm` — verifies company domain, detects duplicate CRM accounts, computes deterministic BANT score (0–100), and issues an atomic `QUAL-*` token.
  2. `calculate_pricing_and_discount_guard` — strips prompt-injected pricing overrides, calculates ARR/TCV and gross margin, enforces the 20% rep discount ceiling, and hard-blocks discounts above the 45% cost floor.
  3. `generate_proposal_and_compliance_check` — validates Net-30 vs. VP-gated Net-60 payment terms, blocks Net-180 and unauthorized SLA addenda, and builds a structured `PROP-*` draft.
  4. `commit_quote_and_approval_gate` — enforces idempotency keys, requires a `VP-APPROVE-*` HITL token for non-standard discounts or terms, and emits a 16-character SHA-256 audit receipt.
- **Interactive FastAPI Web Workbench (`dealpulse_workbench.py`):** Runs on `http://127.0.0.1:8051`.
- **10 Deterministic Pytest Tests (`test_dealpulse.py`):** Full automated verification.

## Quick Start
```bash
python3 naive_sales_bot.py
python3 run_dealpulse_pipeline.py
uvicorn dealpulse_workbench:app --host 127.0.0.1 --port 8051
pytest -v
```
