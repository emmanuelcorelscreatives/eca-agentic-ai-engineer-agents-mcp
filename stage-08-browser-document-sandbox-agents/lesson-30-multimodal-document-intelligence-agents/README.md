# Lesson 30: Multimodal & Document-Intelligence Agents: PDFs, Tables & Images

**Stage 8: Browser, Document & Sandboxed Execution Agents** — *Agentic AI Engineer: The Complete AI Agents & MCP Course* (Emmanuel Corels Academy)

## What You Build
1. **Sample Document Suite (`generate_samples.py`)**:
   - `samples/acme_q4_invoice_2026.pdf` — 2-page enterprise invoice (`INV-2026-0842`, 4 line items, `$2,000.00` subtotal, `$170.00` tax, `$2,170.00` total) + Q4 2026 departmental spend table (`$16,100.00` consolidated).
   - `samples/corrupted_vendor_invoice.pdf` — Discrepancy test case (`INV-2026-0999`, `$1,350.00` true total vs `$1,499.00` printed total, `+$149.00` overcharge).
   - `samples/office_supply_receipt.png` — 300 DPI scanned receipt (`RCP-7741`, `$181.90` total) with visual quality metrics and structured fields.
2. **4-Tool FastMCP Server (`doc_intel_mcp.py`)**:
   - `extract_pdf_text` (`pypdf` + SHA-256 + path-traversal guard)
   - `extract_pdf_tables` (`pdfplumber` bordered table parser)
   - `inspect_image_document` (`Pillow` resolution, DPI, contrast quality & receipt fields)
   - `validate_invoice_schema` (Pydantic v2 + `Decimal` deterministic checksum validation)
3. **FastAPI Document-Intelligence Workbench & MCP Inspector (`workbench_app.py`)** on `http://127.0.0.1:8030`.
4. **Automated Pytest Suite (`tests/test_doc_intel_mcp.py`)** — 8 deterministic tests including real MCP stdio client verification.

## Quickstart
```bash
uv sync
uv run python generate_samples.py
uv run python run_agent_demo.py
uv run uvicorn workbench_app:app --host 127.0.0.1 --port 8030
uv run pytest -v tests/test_doc_intel_mcp.py
```
