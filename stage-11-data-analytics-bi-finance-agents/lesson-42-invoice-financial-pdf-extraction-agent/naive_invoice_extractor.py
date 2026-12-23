#!/usr/bin/env python3
"""FAILURE-FIRST DEMO: Naive float-based PDF invoice extractor with zero validation or idempotency."""

import re, sqlite3
from pathlib import Path
from pypdf import PdfReader

BASE = Path(__file__).parent
SAMPLES = BASE / "samples"
NAIVE_DB = BASE / "data" / "naive_ledger.db"


def run_naive_demo() -> None:
    NAIVE_DB.parent.mkdir(parents=True, exist_ok=True)
    if NAIVE_DB.exists():
        NAIVE_DB.unlink()

    conn = sqlite3.connect(NAIVE_DB)
    conn.execute("""
        CREATE TABLE naive_payables (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_file TEXT,
            vendor TEXT,
            invoice_number TEXT,
            stated_total REAL
        )
    """)

    print("=== NAIVE INVOICE EXTRACTOR (UNVALIDATED FLOAT + NO IDEMPOTENCY) ===")
    float_drift = 0.1 + 0.2
    print(f"[FLOAT DRIFT CHECK] Python binary float 0.1 + 0.2 = {float_drift:.17f}")

    for pdf_path in sorted(SAMPLES.glob("*.pdf")):
        text = "\n".join(page.extract_text() or "" for page in PdfReader(pdf_path).pages)
        vendor = re.search(r"VENDOR_NAME:\s*(.+)", text).group(1).strip()
        inv_no = re.search(r"INVOICE_NUMBER:\s*(.+)", text).group(1).strip()
        stated_total = float(re.search(r"STATED_TOTAL:\s*([0-9.]+)", text).group(1))
        conn.execute(
            "INSERT INTO naive_payables (source_file, vendor, invoice_number, stated_total) VALUES (?, ?, ?, ?)",
            (pdf_path.name, vendor, inv_no, stated_total),
        )
        print(f"  [BLIND POST] {pdf_path.name:<34} | {inv_no:<14} | ${stated_total:>8.2f}")

    conn.commit()
    rows = conn.execute("SELECT COUNT(*), SUM(stated_total) FROM naive_payables").fetchone()
    conn.close()

    true_valid_total = 2084.40
    overstatement = rows[1] - true_valid_total
    print("-" * 74)
    print(f"Naive rows booked       : {rows[0]} (expected 2 valid documents)")
    print(f"Naive Accounts Payable  : ${rows[1]:,.2f}")
    print(f"True Valid Payable      : ${true_valid_total:,.2f}")
    print(f"LEDGER CORRUPTION DELTA : +${overstatement:,.2f} (1 duplicate paid + $100.00 overcharge posted!)")


if __name__ == "__main__":
    run_naive_demo()
