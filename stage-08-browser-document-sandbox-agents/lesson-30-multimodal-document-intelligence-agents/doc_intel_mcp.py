#!/usr/bin/env python3
"""MCP Document-Intelligence Server (MCPServer v2 (stdio transport).

Exposes 4 typed, Pydantic-validated tools confined strictly to samples/:
  1. extract_pdf_text        - Page-by-page selectable text & SHA-256 via pypdf
  2. extract_pdf_tables      - Structured bordered tables via pdfplumber
  3. inspect_image_document  - Image metadata, quality metrics & receipt fields via Pillow
  4. validate_invoice_schema - Deterministic Pydantic + Decimal checksum verification
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pdfplumber
from mcp.server.mcpserver import MCPServer
from PIL import Image, ImageStat
from pypdf import PdfReader

from schemas import InvoiceSchema, verify_invoice_math

SAMPLES_DIR = (Path(__file__).parent / "samples").resolve()
mcp = MCPServer("doc-intel-mcp")


def _safe_sample_path(filename: str) -> Path:
    """Block path traversal; confine all reads strictly inside samples/."""
    candidate = (SAMPLES_DIR / filename).resolve()
    if candidate.parent != SAMPLES_DIR or not candidate.is_file():
        raise ValueError(f"Access denied or missing sample document: {filename}")
    return candidate


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


@mcp.tool()
def extract_pdf_text(filename: str) -> dict[str, Any]:
    """Extract page count, SHA-256 digest, and per-page text from a PDF in samples/."""
    path = _safe_sample_path(filename)
    reader = PdfReader(str(path))
    pages = []
    total_chars = 0
    for idx, page in enumerate(reader.pages, start=1):
        txt = (page.extract_text() or "").strip()
        total_chars += len(txt)
        pages.append({"page": idx, "char_count": len(txt), "text": txt})
    return {
        "filename": path.name,
        "sha256_16": _sha256_file(path),
        "page_count": len(pages),
        "total_chars": total_chars,
        "pages": pages,
    }


@mcp.tool()
def extract_pdf_tables(filename: str) -> dict[str, Any]:
    """Extract structured bordered tables (headers + rows) from every page of a PDF."""
    path = _safe_sample_path(filename)
    extracted: list[dict[str, Any]] = []
    with pdfplumber.open(str(path)) as pdf:
        for page_idx, page in enumerate(pdf.pages, start=1):
            for t_idx, raw_table in enumerate(page.extract_tables() or [], start=1):
                clean = [
                    [(cell or "").strip() for cell in row]
                    for row in raw_table
                    if any((cell or "").strip() for cell in row)
                ]
                if not clean:
                    continue
                extracted.append(
                    {
                        "page": page_idx,
                        "table_index": t_idx,
                        "headers": clean[0],
                        "rows": clean[1:],
                        "row_count": len(clean) - 1,
                    }
                )
    return {
        "filename": path.name,
        "sha256_16": _sha256_file(path),
        "table_count": len(extracted),
        "tables": extracted,
    }


@mcp.tool()
def inspect_image_document(filename: str) -> dict[str, Any]:
    """Inspect a scanned receipt/document image for quality metrics and structured fields."""
    path = _safe_sample_path(filename)
    with Image.open(path) as img:
        gray = img.convert("L")
        stat = ImageStat.Stat(gray)
        dpi = img.info.get("dpi", (72, 72))
        raw_fields = img.info.get("OCRStructuredFields")
        parsed_fields = json.loads(raw_fields) if raw_fields else None
        return {
            "filename": path.name,
            "sha256_16": _sha256_file(path),
            "format": img.format,
            "mode": img.mode,
            "width": img.width,
            "height": img.height,
            "dpi": [round(float(dpi[0])), round(float(dpi[1]))],
            "mean_brightness": round(stat.mean[0], 1),
            "contrast_stddev": round(stat.stddev[0], 1),
            "ocr_ready": stat.stddev[0] >= 25.0 and img.width >= 600,
            "document_type": img.info.get("DocumentType", "UNKNOWN"),
            "extracted_fields": parsed_fields,
        }


@mcp.tool()
def validate_invoice_schema(
    invoice_id: str,
    vendor: str,
    line_items: list[dict[str, Any]],
    subtotal: float,
    tax: float,
    total: float,
) -> dict[str, Any]:
    """Validate structured invoice JSON against Pydantic schema and deterministic checksum math."""
    invoice = InvoiceSchema(
        invoice_id=invoice_id,
        vendor=vendor,
        line_items=line_items,
        subtotal=subtotal,
        tax=tax,
        total=total,
    )
    return verify_invoice_math(invoice).model_dump()


if __name__ == "__main__":
    mcp.run(transport="stdio")
