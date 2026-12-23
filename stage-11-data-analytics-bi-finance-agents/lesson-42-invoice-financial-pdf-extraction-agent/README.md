# Lesson 42: Invoice, Receipt & Financial Statement Extraction Agent (LedgerLens)

**Stage 11 — Data Analytics, BI & Finance Agents**
*Agentic AI Engineer: The Complete AI Agents & MCP Course — Emmanuel Corels Academy*

## What You Build
**LedgerLens** is a deterministic financial document extraction and accounting ledger agent powered by a **4-Tool FastMCP Server**, **strict Pydantic `Decimal` validation** (never binary `float` money!), **idempotent duplicate invoice blocking**, **math-mismatch quarantine routing**, and a **live FastAPI 4K Web Workbench** on port `8042`.

## Quickstart
```bash
uv sync
uv run python generate_sample_pdfs.py
uv run python naive_invoice_extractor.py
uv run python ledgerlens_agent.py --reset --all
uv run pytest -v
uv run uvicorn ledgerlens_workbench:app --host 127.0.0.1 --port 8042
```
