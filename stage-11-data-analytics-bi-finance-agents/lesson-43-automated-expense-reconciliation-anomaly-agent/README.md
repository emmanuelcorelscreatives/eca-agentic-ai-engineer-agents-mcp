# Lesson 43: Automated Expense Reconciliation & Anomaly-Detection Agent with Audit Trail (ReconGuard)

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course (Stage 11: Data Analytics, BI & Finance Agents)  
**Instructor:** Emmanuel Corels — Emmanuel Corels Academy (`www.emmanuelcorels.com`)

## What You Build
**ReconGuard** is a deterministic 4-tool FastMCP expense reconciliation and anomaly-detection server paired with an interactive FastAPI web workbench on port `8043`.

### 4 FastMCP Tools (`mcp_recon_server.py`)
1. `ingest_and_match_expenses` — Exact `Decimal` matching of corporate card charges (`card_transactions.csv`) against submitted employee receipts (`submitted_receipts.json`) with deterministic SHA-256 fingerprints.
2. `detect_expense_anomalies` — Flags duplicate reimbursements, split-transaction structuring (multiple charges just below the `$500.00` manager-approval ceiling), unreceipted/weekend/banned-category policy violations, and statistical outliers (IQR / z-score).
3. `route_reconciliation_decisions` — Auto-approves clean matched items, quarantines anomalies into a human finance review queue, and appends every decision to an append-only SQLite SHA-256 hash-chained audit trail.
4. `generate_audit_reconciliation_report` — Deterministic reconciliation summary proving total matched, approved, quarantined, and verified hash-chain integrity.

## Quickstart
```bash
uv sync
uv run python generate_expense_batch.py
uv run python naive_reconciler.py
uv run python reconguard_agent.py --reset
uv run uvicorn reconguard_workbench:app --host 127.0.0.1 --port 8043
uv run pytest -v
```
