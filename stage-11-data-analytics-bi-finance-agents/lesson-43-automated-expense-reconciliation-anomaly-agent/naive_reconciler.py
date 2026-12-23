#!/usr/bin/env python3
"""Failure-First Demo: Naive float-based expense auto-approver with zero anomaly controls."""

from __future__ import annotations

import csv
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
SINGLE_TXN_LIMIT = 2500.0  # Naive single-row ceiling using binary float


def main() -> None:
    csv_path = DATA_DIR / "card_transactions.csv"
    with csv_path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    approved_total = 0.0
    approved_count = 0

    print("=== NAIVE FLOAT EXPENSE AUTO-APPROVER (NO RECONCILIATION / NO AUDIT) ===")
    for r in rows:
        amt = float(r["amount"])
        if amt <= SINGLE_TXN_LIMIT:
            approved_total += amt
            approved_count += 1
            print(
                f"  [AUTO-APPROVED] {r['txn_id']} | {r['employee_id']} | "
                f"{r['vendor']:<25} | ${amt:8.2f} | {r['txn_date']}"
            )

    clean_authorized = 1000.0
    leakage = approved_total - clean_authorized
    print("-" * 78)
    print(f"Approved Count   : {approved_count}/{len(rows)} transactions blindly paid")
    print(f"Approved Total   : ${approved_total:,.2f} (binary float)")
    print(f"True Clean Spend : ${clean_authorized:,.2f} (5 legitimate matched items)")
    print(f"LEAKAGE DETECTED : +${leakage:,.2f} paid in duplicates, split bills, luxury & outliers!")


if __name__ == "__main__":
    main()
