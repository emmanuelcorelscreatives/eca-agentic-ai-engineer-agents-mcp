#!/usr/bin/env python3
"""Real MCP stdio client demonstrating end-to-end multimodal document intelligence."""

from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).parent
AUDIT_LOG = ROOT / "audit_log.json"


def _money(val: str) -> float:
    return float(re.sub(r"[^0-9.-]", "", val))


def parse_invoice_from_tables(tables_payload: dict[str, Any], text_payload: dict[str, Any]) -> dict[str, Any]:
    """Convert extracted PDF tables + page-1 text into InvoiceSchema arguments."""
    page1_text = text_payload["pages"][0]["text"]
    inv_match = re.search(r"INV-\d{4}-\d{4}", page1_text)
    invoice_id = inv_match.group(0) if inv_match else "INV-UNKNOWN"
    first_line = page1_text.splitlines()[0].strip()
    vendor = re.split(r"(?<=INC\.)|(?<=LLC)", first_line)[0].split("Invoice ID")[0].strip()

    item_table = next(t for t in tables_payload["tables"] if "SKU" in t["headers"])
    totals_table = next(
        t for t in tables_payload["tables"]
        if any("Subtotal" in cell for cell in [t["headers"][0]] + [r[0] for r in t["rows"]])
    )

    line_items = [
        {
            "sku": r[0],
            "description": r[1],
            "qty": int(r[2]),
            "unit_price": _money(r[3]),
            "amount": _money(r[4]),
        }
        for r in item_table["rows"]
    ]

    all_tot_rows = [totals_table["headers"]] + totals_table["rows"]
    tot_map = {r[0].split("(")[0].strip().lower(): _money(r[1]) for r in all_tot_rows}
    return {
        "invoice_id": invoice_id,
        "vendor": vendor,
        "line_items": line_items,
        "subtotal": tot_map["subtotal"],
        "tax": tot_map["tax"],
        "total": tot_map["total due"],
    }


async def call_json_tool(session: ClientSession, name: str, args: dict[str, Any], audit: list[dict[str, Any]]) -> dict[str, Any]:
    t0 = time.perf_counter()
    res = await session.call_tool(name, args)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    payload = json.loads(res.content[0].text)
    audit.append({"tool": name, "args_summary": args.get("filename") or args.get("invoice_id"), "latency_ms": ms})
    return payload


async def main() -> None:
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "doc_intel_mcp.py")],
    )
    audit: list[dict[str, Any]] = []
    async with stdio_client(server) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [t.name for t in tools.tools]
            print(f"[MCP] Connected over stdio | {len(tool_names)} tools: {', '.join(tool_names)}")

            # 1. Valid 2-page PDF invoice + Q4 table
            t_valid = await call_json_tool(session, "extract_pdf_text", {"filename": "acme_q4_invoice_2026.pdf"}, audit)
            tbl_valid = await call_json_tool(session, "extract_pdf_tables", {"filename": "acme_q4_invoice_2026.pdf"}, audit)
            inv_valid = parse_invoice_from_tables(tbl_valid, t_valid)
            val_valid = await call_json_tool(session, "validate_invoice_schema", inv_valid, audit)
            print(
                f"[DOC 1] {t_valid['filename']} | pages={t_valid['page_count']} tables={tbl_valid['table_count']} "
                f"| total=${val_valid['reported_total']:.2f} | passed={val_valid['passed']}"
            )

            # 2. Corrupted PDF invoice ($149.00 discrepancy)
            t_bad = await call_json_tool(session, "extract_pdf_text", {"filename": "corrupted_vendor_invoice.pdf"}, audit)
            tbl_bad = await call_json_tool(session, "extract_pdf_tables", {"filename": "corrupted_vendor_invoice.pdf"}, audit)
            inv_bad = parse_invoice_from_tables(tbl_bad, t_bad)
            val_bad = await call_json_tool(session, "validate_invoice_schema", inv_bad, audit)
            print(
                f"[DOC 2] {t_bad['filename']} | computed=${val_bad['computed_total']:.2f} "
                f"reported=${val_bad['reported_total']:.2f} | discrepancy=${val_bad['discrepancy_usd']:.2f} "
                f"| passed={val_bad['passed']}"
            )

            # 3. High-res scanned receipt PNG
            img_res = await call_json_tool(session, "inspect_image_document", {"filename": "office_supply_receipt.png"}, audit)
            fields = img_res["extracted_fields"]
            val_img = await call_json_tool(
                session,
                "validate_invoice_schema",
                {
                    "invoice_id": fields["invoice_id"],
                    "vendor": fields["vendor"],
                    "line_items": fields["line_items"],
                    "subtotal": fields["subtotal"],
                    "tax": fields["tax"],
                    "total": fields["total"],
                },
                audit,
            )
            print(
                f"[DOC 3] {img_res['filename']} | {img_res['width']}x{img_res['height']}@{img_res['dpi'][0]}dpi "
                f"| total=${val_img['reported_total']:.2f} | passed={val_img['passed']}"
            )

    AUDIT_LOG.write_text(json.dumps({"tool_calls": audit}, indent=2))
    print(f"[AUDIT] Recorded {len(audit)} verified MCP tool calls -> {AUDIT_LOG.name}")


if __name__ == "__main__":
    asyncio.run(main())
