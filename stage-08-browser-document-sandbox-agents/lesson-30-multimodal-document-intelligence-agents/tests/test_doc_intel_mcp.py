"""Automated Pytest verification suite for Lesson 30 Document-Intelligence MCP Agent."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from doc_intel_mcp import (
    extract_pdf_tables,
    extract_pdf_text,
    inspect_image_document,
    validate_invoice_schema,
)
from run_agent_demo import parse_invoice_from_tables
from workbench_app import app

ROOT = Path(__file__).resolve().parent.parent


def test_extract_pdf_text_valid_invoice():
    res = extract_pdf_text("acme_q4_invoice_2026.pdf")
    assert res["page_count"] == 2
    assert "INV-2026-0842" in res["pages"][0]["text"]
    assert "Q4 2026 Quarterly Spend Breakdown" in res["pages"][1]["text"]
    assert len(res["sha256_16"]) == 16


def test_extract_pdf_tables_returns_invoice_and_q4_tables():
    res = extract_pdf_tables("acme_q4_invoice_2026.pdf")
    assert res["table_count"] == 4
    item_tbl = next(t for t in res["tables"] if "SKU" in t["headers"])
    assert item_tbl["row_count"] == 4
    q4_tbl = next(t for t in res["tables"] if "Department" in t["headers"])
    assert q4_tbl["row_count"] == 4


def test_validate_invoice_schema_passes_valid_pdf():
    txt = extract_pdf_text("acme_q4_invoice_2026.pdf")
    tbl = extract_pdf_tables("acme_q4_invoice_2026.pdf")
    parsed = parse_invoice_from_tables(tbl, txt)
    val = validate_invoice_schema(**parsed)
    assert val["passed"] is True
    assert val["computed_subtotal"] == 2000.0
    assert val["computed_total"] == 2170.0
    assert val["discrepancy_usd"] == 0.0


def test_validate_invoice_schema_catches_discrepancy():
    txt = extract_pdf_text("corrupted_vendor_invoice.pdf")
    tbl = extract_pdf_tables("corrupted_vendor_invoice.pdf")
    parsed = parse_invoice_from_tables(tbl, txt)
    val = validate_invoice_schema(**parsed)
    assert val["passed"] is False
    assert val["computed_total"] == 1350.0
    assert val["reported_total"] == 1499.0
    assert val["discrepancy_usd"] == 149.0
    assert any("checksum mismatch" in err.lower() for err in val["errors"])


def test_inspect_image_document_and_validate_receipt():
    img = inspect_image_document("office_supply_receipt.png")
    assert img["format"] == "PNG"
    assert img["width"] == 920 and img["height"] == 1220
    assert img["dpi"] == [300, 300]
    assert img["ocr_ready"] is True
    f = img["extracted_fields"]
    val = validate_invoice_schema(
        invoice_id=f["invoice_id"],
        vendor=f["vendor"],
        line_items=f["line_items"],
        subtotal=f["subtotal"],
        tax=f["tax"],
        total=f["total"],
    )
    assert val["passed"] is True
    assert val["computed_total"] == 181.9


def test_path_traversal_is_blocked():
    with pytest.raises(ValueError, match="Access denied"):
        extract_pdf_text("../pyproject.toml")


def test_fastapi_workbench_inspect_endpoints():
    client = TestClient(app)
    r_ok = client.get("/api/inspect/acme_q4_invoice_2026.pdf")
    assert r_ok.status_code == 200
    assert r_ok.json()["validation"]["passed"] is True

    r_bad = client.get("/api/inspect/corrupted_vendor_invoice.pdf")
    assert r_bad.status_code == 200
    assert r_bad.json()["validation"]["passed"] is False
    assert r_bad.json()["validation"]["discrepancy_usd"] == 149.0


def test_real_mcp_stdio_session_lists_and_runs_tools():
    async def _run():
        server = StdioServerParameters(
            command=sys.executable,
            args=[str(ROOT / "doc_intel_mcp.py")],
        )
        async with stdio_client(server) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                tools = await session.list_tools()
                names = {t.name for t in tools.tools}
                assert names == {
                    "extract_pdf_text",
                    "extract_pdf_tables",
                    "inspect_image_document",
                    "validate_invoice_schema",
                }
                out = await session.call_tool("extract_pdf_text", {"filename": "acme_q4_invoice_2026.pdf"})
                payload = json.loads(out.content[0].text)
                assert payload["page_count"] == 2

    asyncio.run(_run())
