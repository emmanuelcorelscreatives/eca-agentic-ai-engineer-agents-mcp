#!/usr/bin/env python3
"""Generate 4 realistic financial PDF documents on disk for LedgerLens (Lesson 42)."""

from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

SAMPLES = Path(__file__).parent / "samples"
SAMPLES.mkdir(parents=True, exist_ok=True)


def write_financial_pdf(
    filename: str,
    doc_type: str,
    vendor: str,
    invoice_no: str,
    doc_date: str,
    currency: str,
    category: str,
    items: list[tuple[str, str]],
    subtotal: str,
    tax: str,
    total: str,
    note: str = "",
) -> Path:
    out = SAMPLES / filename
    c = canvas.Canvas(str(out), pagesize=letter)
    c.setTitle(f"{doc_type} {invoice_no} - {vendor}")
    y = 740
    c.setFont("Helvetica-Bold", 16)
    c.drawString(54, y, f"{vendor}")
    y -= 22
    c.setFont("Helvetica", 11)
    c.drawString(54, y, f"DOCUMENT_TYPE: {doc_type}")
    y -= 16
    c.drawString(54, y, f"VENDOR_NAME: {vendor}")
    y -= 16
    c.drawString(54, y, f"INVOICE_NUMBER: {invoice_no}")
    y -= 16
    c.drawString(54, y, f"DOCUMENT_DATE: {doc_date}")
    y -= 16
    c.drawString(54, y, f"CURRENCY: {currency}")
    y -= 16
    c.drawString(54, y, f"EXPENSE_CATEGORY: {category}")
    y -= 26
    c.setFont("Helvetica-Bold", 11)
    c.drawString(54, y, "LINE_ITEMS:")
    y -= 18
    c.setFont("Helvetica", 10)
    for desc, amt in items:
        c.drawString(64, y, f"ITEM | {desc} | {amt}")
        y -= 16
    y -= 12
    c.setFont("Helvetica-Bold", 11)
    c.drawString(54, y, f"SUBTOTAL: {subtotal}")
    y -= 16
    c.drawString(54, y, f"TAX_AMOUNT: {tax}")
    y -= 16
    c.drawString(54, y, f"STATED_TOTAL: {total}")
    if note:
        y -= 24
        c.setFont("Helvetica-Oblique", 9)
        c.drawString(54, y, f"NOTE: {note}")
    c.showPage()
    c.save()
    return out


def generate_all() -> list[Path]:
    return [
        write_financial_pdf(
            filename="inv_2026_1041_cloudcore.pdf",
            doc_type="INVOICE",
            vendor="CloudCore Infrastructure LLC",
            invoice_no="INV-2026-1041",
            doc_date="2026-12-01",
            currency="USD",
            category="Cloud Infrastructure",
            items=[
                ("GPU Cluster Compute (120 hrs @ $12.50)", "1500.00"),
                ("Managed Postgres Storage (500 GB)", "245.50"),
                ("Private VPC Egress Bandwidth", "104.50"),
            ],
            subtotal="1850.00",
            tax="148.00",
            total="1998.00",
            note="Net 30 terms. Remit via ACH to CloudCore Infrastructure LLC.",
        ),
        write_financial_pdf(
            filename="inv_2026_1042_duplicate.pdf",
            doc_type="INVOICE",
            vendor="CloudCore Infrastructure LLC",
            invoice_no="INV-2026-1041",
            doc_date="2026-12-01",
            currency="USD",
            category="Cloud Infrastructure",
            items=[
                ("GPU Cluster Compute (120 hrs @ $12.50)", "1500.00"),
                ("Managed Postgres Storage (500 GB)", "245.50"),
                ("Private VPC Egress Bandwidth", "104.50"),
            ],
            subtotal="1850.00",
            tax="148.00",
            total="1998.00",
            note="Duplicate portal re-export copy of INV-2026-1041.",
        ),
        write_financial_pdf(
            filename="inv_2026_1043_math_mismatch.pdf",
            doc_type="INVOICE",
            vendor="Apex Data Systems Inc",
            invoice_no="INV-2026-1043",
            doc_date="2026-12-03",
            currency="USD",
            category="Software Subscriptions",
            items=[
                ("Enterprise API Gateway License", "899.95"),
                ("Priority SLA Support Add-On", "250.05"),
            ],
            subtotal="1150.00",
            tax="92.00",
            total="1342.00",
            note="Stated total contains a $100.00 billing discrepancy vs line items + tax ($1242.00).",
        ),
        write_financial_pdf(
            filename="receipt_2026_881_travel.pdf",
            doc_type="RECEIPT",
            vendor="MetroRail Express Transit",
            invoice_no="RCP-2026-881",
            doc_date="2026-12-04",
            currency="USD",
            category="Business Travel",
            items=[
                ("Airport Express Roundtrip Pass", "64.30"),
                ("Station Lounge Wi-Fi Access", "15.70"),
            ],
            subtotal="80.00",
            tax="6.40",
            total="86.40",
            note="Paid via corporate travel card ending 4419.",
        ),
    ]


if __name__ == "__main__":
    created = generate_all()
    print(f"Generated {len(created)} authentic sample financial PDFs in {SAMPLES}:")
    for p in created:
        print(f"  - {p.name} ({p.stat().st_size} bytes)")
