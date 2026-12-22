#!/usr/bin/env python3
"""Generate realistic sample documents for Lesson 30:
1. samples/acme_q4_invoice_2026.pdf      (2-page vendor invoice + Q4 quarterly financial table)
2. samples/corrupted_vendor_invoice.pdf  (1-page invoice with intentional $149.00 checksum discrepancy)
3. samples/office_supply_receipt.png     (high-res scanned receipt PNG with structured metadata)
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

SAMPLES = Path(__file__).parent / "samples"
STATIC = Path(__file__).parent / "static"
SAMPLES.mkdir(parents=True, exist_ok=True)
STATIC.mkdir(parents=True, exist_ok=True)


def build_valid_invoice_pdf(path: Path) -> None:
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "InvTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#1E1B4B"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "InvSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "InvH2",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#B45309"),
        spaceBefore=10,
        spaceAfter=8,
    )

    story = []
    story.append(Paragraph("APEX CLOUD INFRASTRUCTURE INC.", title_style))
    story.append(Paragraph("Enterprise Compute &amp; Managed AI Billing | billing@apexcloud.example", sub_style))

    meta_table = Table(
        [
            ["Invoice ID:", "INV-2026-0842", "Issue Date:", "2026-12-15"],
            ["Bill To:", "Meridian Fintech Labs", "Due Date:", "2027-01-14"],
            ["Account Tier:", "Enterprise AI", "Currency:", "USD"],
        ],
        colWidths=[1.15 * inch, 2.35 * inch, 1.15 * inch, 2.35 * inch],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 14))
    story.append(Paragraph("Itemized Charges (Page 1)", h2_style))

    items_data = [
        ["SKU", "Description", "Qty", "Unit Price", "Amount"],
        ["GPU-H100", "GPU Compute Cluster (H100 x4)", "120", "$4.50", "$540.00"],
        ["VDB-ENT", "Managed Vector DB (Enterprise)", "1", "$850.00", "$850.00"],
        ["VPC-EGR", "Dedicated VPC Egress (TB)", "18", "$12.00", "$216.00"],
        ["SRE-247", "24/7 Priority SRE Support", "1", "$394.00", "$394.00"],
    ]
    items_table = Table(
        items_data,
        colWidths=[0.95 * inch, 3.05 * inch, 0.7 * inch, 1.1 * inch, 1.2 * inch],
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E1B4B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor("#94A3B8")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FFFBEB")]),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(items_table)
    story.append(Spacer(1, 12))

    totals_table = Table(
        [
            ["Subtotal", "$2,000.00"],
            ["Tax (8.5%)", "$170.00"],
            ["Total Due", "$2,170.00"],
        ],
        colWidths=[5.8 * inch, 1.2 * inch],
    )
    totals_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("FONTNAME", (0, 0), (-1, 1), "Helvetica"),
                ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
                ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#FEF3C7")),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(totals_table)
    story.append(PageBreak())

    # Page 2: Q4 Quarterly Financial Breakdown
    story.append(Paragraph("Q4 2026 Quarterly Spend Breakdown (Page 2)", h2_style))
    story.append(
        Paragraph(
            "Departmental cloud allocation summary across October, November, and December 2026.",
            sub_style,
        )
    )
    q4_data = [
        ["Department", "Oct 2026", "Nov 2026", "Dec 2026", "Q4 Total"],
        ["Platform Engineering", "$1,420.00", "$1,510.00", "$1,680.00", "$4,610.00"],
        ["AI Research", "$2,800.00", "$3,150.00", "$3,400.00", "$9,350.00"],
        ["Security Ops", "$690.00", "$710.00", "$740.00", "$2,140.00"],
        ["Consolidated Total", "$4,910.00", "$5,370.00", "$5,820.00", "$16,100.00"],
    ]
    q4_table = Table(
        q4_data,
        colWidths=[2.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch],
    )
    q4_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#312E81")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EEF2FF")),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor("#94A3B8")),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(q4_table)
    story.append(Spacer(1, 16))
    story.append(
        Paragraph(
            "Payment Terms: Net 30. All invoices are verified by deterministic schema checksum before AP approval.",
            sub_style,
        )
    )
    doc.build(story)


def build_corrupted_invoice_pdf(path: Path) -> None:
    """Intentional checksum mismatch: items sum to $1,250.00 + $100.00 tax = $1,350.00,
    but printed Total Due claims $1,499.00 (+$149.00 overcharge)."""
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BadTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#991B1B"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "BadSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    story = [
        Paragraph("SHADOWFAX LOGISTICS LLC", title_style),
        Paragraph("Invoice ID: INV-2026-0999 | Issue Date: 2026-12-19 | Bill To: Meridian Fintech Labs", sub_style),
    ]
    bad_items = [
        ["SKU", "Description", "Qty", "Unit Price", "Amount"],
        ["FRT-101", "Express Server Rack Freight", "1", "$900.00", "$900.00"],
        ["INS-202", "Transit Hardware Insurance", "1", "$350.00", "$350.00"],
    ]
    t1 = Table(bad_items, colWidths=[0.95 * inch, 3.05 * inch, 0.7 * inch, 1.1 * inch, 1.2 * inch])
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7F1D1D")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor("#FCA5A5")),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(t1)
    story.append(Spacer(1, 12))
    t2 = Table(
        [
            ["Subtotal", "$1,250.00"],
            ["Tax (8.0%)", "$100.00"],
            ["Total Due", "$1,499.00"],
        ],
        colWidths=[5.8 * inch, 1.2 * inch],
    )
    t2.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
                ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#FEE2E2")),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#FCA5A5")),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(t2)
    doc.build(story)


def build_receipt_png(path: Path) -> None:
    w, h = 920, 1220
    img = Image.new("RGB", (w, h), (250, 248, 242))
    draw = ImageDraw.Draw(img)

    draw.rectangle([28, 28, w - 28, h - 28], outline=(214, 211, 209), width=3)
    draw.rectangle([42, 42, w - 42, 175], fill=(30, 27, 75))

    font_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font_mono = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    font_mono_b = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

    f_title = ImageFont.truetype(font_bold, 38)
    f_sub = ImageFont.truetype(font_mono, 22)
    f_row = ImageFont.truetype(font_mono, 24)
    f_row_b = ImageFont.truetype(font_mono_b, 26)
    f_tot = ImageFont.truetype(font_bold, 32)

    draw.text((76, 68), "NOVATECH SUPPLY CO.", font=f_title, fill=(251, 191, 36))
    draw.text((76, 122), "Hardware & Lab Equipment | Store #404", font=f_sub, fill=(226, 232, 240))

    y = 215
    draw.text((70, y), "RECEIPT ID:  RCP-7741", font=f_row_b, fill=(30, 41, 59)); y += 42
    draw.text((70, y), "DATE:        2026-12-18 14:22 UTC", font=f_row, fill=(51, 65, 85)); y += 42
    draw.text((70, y), "CUSTOMER:    Meridian Fintech Labs", font=f_row, fill=(51, 65, 85)); y += 52
    draw.line([(70, y), (w - 70, y)], fill=(148, 163, 184), width=2); y += 30

    draw.text((70, y), "ITEM                         QTY    AMOUNT", font=f_row_b, fill=(30, 27, 75)); y += 44
    draw.line([(70, y), (w - 70, y)], fill=(203, 213, 225), width=2); y += 28

    rows = [
        ("USB-C Dock Pro", "1", "$89.00"),
        ("4K DisplayPort Cable", "2", "$38.00"),
        ("Mechanical Keycap Set", "1", "$43.00"),
    ]
    for desc, qty, amt in rows:
        line = f"{desc:<28} {qty:>3}  {amt:>8}"
        draw.text((70, y), line, font=f_row, fill=(15, 23, 42))
        y += 50

    y += 20
    draw.line([(70, y), (w - 70, y)], fill=(148, 163, 184), width=2); y += 36
    draw.text((70, y), f"{'SUBTOTAL':<32}  {'$170.00':>8}", font=f_row, fill=(30, 41, 59)); y += 46
    draw.text((70, y), f"{'TAX (7.0%)':<32}  {'$11.90':>8}", font=f_row, fill=(30, 41, 59)); y += 56

    draw.rectangle([62, y - 10, w - 62, y + 58], fill=(254, 243, 199), outline=(217, 119, 6), width=2)
    draw.text((76, y + 6), f"{'TOTAL PAID':<22} {'$181.90':>10}", font=f_tot, fill=(146, 64, 14))
    y += 105

    draw.text((70, y), "AUTH CODE: 884219 | VISA **** 4242", font=f_sub, fill=(71, 85, 105)); y += 42
    draw.text((70, y), "STATUS: VERIFIED POS SCAN (300 DPI)", font=f_sub, fill=(5, 150, 105))

    meta = PngImagePlugin.PngInfo()
    receipt_payload = {
        "invoice_id": "RCP-7741",
        "vendor": "NovaTech Supply Co.",
        "issue_date": "2026-12-18",
        "line_items": [
            {"sku": "USB-DOCK", "description": "USB-C Dock Pro", "qty": 1, "unit_price": 89.0, "amount": 89.0},
            {"sku": "DP-4K-CBL", "description": "4K DisplayPort Cable", "qty": 2, "unit_price": 19.0, "amount": 38.0},
            {"sku": "KEYCAP-M", "description": "Mechanical Keycap Set", "qty": 1, "unit_price": 43.0, "amount": 43.0},
        ],
        "subtotal": 170.0,
        "tax": 11.9,
        "total": 181.9,
    }
    meta.add_text("DocumentType", "POS_RECEIPT_SCAN")
    meta.add_text("OCRStructuredFields", json.dumps(receipt_payload))
    img.save(path, format="PNG", dpi=(300, 300), pnginfo=meta)


def render_pdf_previews() -> None:
    """Render high-res PNG previews of PDFs into static/ for the FastAPI Workbench UI."""
    for stem in ("acme_q4_invoice_2026", "corrupted_vendor_invoice"):
        pdf = SAMPLES / f"{stem}.pdf"
        out_prefix = STATIC / stem
        subprocess.run(
            ["pdftoppm", "-png", "-r", "150", str(pdf), str(out_prefix)],
            check=True,
        )


def main() -> None:
    build_valid_invoice_pdf(SAMPLES / "acme_q4_invoice_2026.pdf")
    build_corrupted_invoice_pdf(SAMPLES / "corrupted_vendor_invoice.pdf")
    build_receipt_png(SAMPLES / "office_supply_receipt.png")
    render_pdf_previews()
    print("Generated sample documents:")
    for p in sorted(SAMPLES.iterdir()):
        print(f"  {p.name} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
