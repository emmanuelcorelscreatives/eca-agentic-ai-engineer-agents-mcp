# Lesson 50: CartPilot — E-Commerce Catalog, Inventory & Dynamic Order-Fulfillment MCP Agent (Port 8050)

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course (Stage 13)  
**Instructor:** Emmanuel Corels · Emmanuel Corels Academy  

## Everyday Mental Picture
Think of **CartPilot** as a **Warehouse Dispatch Clipboard & Stockroom Cage with a Price-Tag Floor Lock**:
- Before promising any shopper an item, the stockroom clerk physically locks the bin count (**atomic multi-warehouse reservation**).
- Before honoring coupons, the clerk checks the printed price-floor sticker (**non-stackable promo ledger & gross-margin floor**).
- Before printing shipping labels, the dispatch desk routes from the closest stocked shelf (**split-shipment routing**) and blocks lithium batteries from air-express (**hazmat compliance**).
- Before releasing below-floor enterprise discounts or retried webhooks, the clerk checks the **idempotency lock** and requires an **Operations Manager HITL token (`OPS-APPROVE-*`)**, logging a **16-character SHA-256 fulfillment receipt**.

## Files Included
- `sample_orders.py` — Live multi-warehouse SKU catalog (`WH-EAST`, `WH-CENTRAL`, `WH-WEST`), promo ledger, and 4 realistic e-commerce scenarios (`ORD-5001` through `ORD-5004`).
- `naive_commerce_bot.py` — Failure-first demo showing flash-sale oversells, promo-stacking/prompt-injected $12 cameras, and forbidden hazmat air-express duplicate shipments.
- `cartpilot_agent.py` — 4-tool FastMCP server (`lookup_catalog_and_reserve_stock`, `validate_pricing_and_promo_floor`, `plan_fulfillment_and_carrier_routing`, `commit_order_and_dispatch_gate`).
- `run_cartpilot_pipeline.py` — End-to-end CLI pipeline runner across all 4 orders, manager HITL sign-off, and duplicate idempotency replay.
- `cartpilot_workbench.py` — Live FastAPI Web Workbench on port `8050`.
- `tests/test_cartpilot.py` — 10-test deterministic `pytest` verification suite.

## Commands Covered
```bash
python3 naive_commerce_bot.py
nl -ba cartpilot_agent.py | sed -n '50,115p'
clear && nl -ba cartpilot_agent.py | sed -n '236,304p'
python3 run_cartpilot_pipeline.py
uvicorn cartpilot_workbench:app --host 127.0.0.1 --port 8050
pytest -v
```
