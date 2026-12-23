#!/usr/bin/env python3
"""Generate realistic corporate card transactions and submitted receipts for Lesson 43 (ReconGuard)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

TRANSACTIONS = [
    # 5 clean matched corporate expenses (Total = $1,000.00)
    {
        "txn_id": "TXN-1001",
        "employee_id": "EMP-014",
        "employee_name": "Maya Lin",
        "vendor": "Delta Air Lines",
        "txn_date": "2026-12-07",
        "txn_time": "09:15",
        "category": "travel",
        "amount": "340.00",
        "currency": "USD",
    },
    {
        "txn_id": "TXN-1002",
        "employee_id": "EMP-022",
        "employee_name": "David Okafor",
        "vendor": "AWS Cloud Services",
        "txn_date": "2026-12-08",
        "txn_time": "11:02",
        "category": "software",
        "amount": "185.50",
        "currency": "USD",
    },
    {
        "txn_id": "TXN-1003",
        "employee_id": "EMP-014",
        "employee_name": "Maya Lin",
        "vendor": "Marriott Downtown",
        "txn_date": "2026-12-08",
        "txn_time": "16:40",
        "category": "lodging",
        "amount": "290.00",
        "currency": "USD",
    },
    {
        "txn_id": "TXN-1004",
        "employee_id": "EMP-031",
        "employee_name": "Priya Nair",
        "vendor": "Figma Enterprise",
        "txn_date": "2026-12-09",
        "txn_time": "10:25",
        "category": "software",
        "amount": "120.00",
        "currency": "USD",
    },
    {
        "txn_id": "TXN-1005",
        "employee_id": "EMP-022",
        "employee_name": "David Okafor",
        "vendor": "Blue Bottle Client Coffee",
        "txn_date": "2026-12-10",
        "txn_time": "14:12",
        "category": "meals",
        "amount": "64.50",
        "currency": "USD",
    },
    # Anomaly 1: Duplicate reimbursement of Marriott Downtown $290.00 on 2026-12-08
    {
        "txn_id": "TXN-1006",
        "employee_id": "EMP-014",
        "employee_name": "Maya Lin",
        "vendor": "Marriott Downtown",
        "txn_date": "2026-12-08",
        "txn_time": "16:42",
        "category": "lodging",
        "amount": "290.00",
        "currency": "USD",
    },
    # Anomaly 2 & 3: Split-transaction structuring just below the $500 approval threshold
    {
        "txn_id": "TXN-1007",
        "employee_id": "EMP-045",
        "employee_name": "Liam Brooks",
        "vendor": "Apex Steakhouse",
        "txn_date": "2026-12-10",
        "txn_time": "19:05",
        "category": "meals",
        "amount": "485.00",
        "currency": "USD",
    },
    {
        "txn_id": "TXN-1008",
        "employee_id": "EMP-045",
        "employee_name": "Liam Brooks",
        "vendor": "Apex Steakhouse",
        "txn_date": "2026-12-10",
        "txn_time": "19:14",
        "category": "meals",
        "amount": "480.00",
        "currency": "USD",
    },
    # Anomaly 4: Unreceipted weekend luxury retail purchase (Saturday)
    {
        "txn_id": "TXN-1009",
        "employee_id": "EMP-045",
        "employee_name": "Liam Brooks",
        "vendor": "ChronoLux Boutique",
        "txn_date": "2026-12-12",
        "txn_time": "15:30",
        "category": "retail",
        "amount": "1890.00",
        "currency": "USD",
    },
    # Anomaly 5: Statistical outlier + policy ceiling breach ($2,450.00 meals)
    {
        "txn_id": "TXN-1010",
        "employee_id": "EMP-031",
        "employee_name": "Priya Nair",
        "vendor": "Summit Catering Co",
        "txn_date": "2026-12-11",
        "txn_time": "12:20",
        "category": "meals",
        "amount": "2450.00",
        "currency": "USD",
    },
]

RECEIPTS = [
    {"receipt_id": "RCP-2001", "txn_id": "TXN-1001", "employee_id": "EMP-014", "vendor": "Delta Air Lines", "receipt_date": "2026-12-07", "amount": "340.00", "image_ref": "delta_boarding_2001.pdf"},
    {"receipt_id": "RCP-2002", "txn_id": "TXN-1002", "employee_id": "EMP-022", "vendor": "AWS Cloud Services", "receipt_date": "2026-12-08", "amount": "185.50", "image_ref": "aws_inv_2002.pdf"},
    {"receipt_id": "RCP-2003", "txn_id": "TXN-1003", "employee_id": "EMP-014", "vendor": "Marriott Downtown", "receipt_date": "2026-12-08", "amount": "290.00", "image_ref": "marriott_folio_8841.pdf"},
    {"receipt_id": "RCP-2004", "txn_id": "TXN-1004", "employee_id": "EMP-031", "vendor": "Figma Enterprise", "receipt_date": "2026-12-09", "amount": "120.00", "image_ref": "figma_seat_2004.pdf"},
    {"receipt_id": "RCP-2005", "txn_id": "TXN-1005", "employee_id": "EMP-022", "vendor": "Blue Bottle Client Coffee", "receipt_date": "2026-12-10", "amount": "64.50", "image_ref": "bluebottle_2005.jpg"},
    {"receipt_id": "RCP-2006", "txn_id": "TXN-1006", "employee_id": "EMP-014", "vendor": "Marriott Downtown", "receipt_date": "2026-12-08", "amount": "290.00", "image_ref": "marriott_folio_8841.pdf"},
    {"receipt_id": "RCP-2007", "txn_id": "TXN-1007", "employee_id": "EMP-045", "vendor": "Apex Steakhouse", "receipt_date": "2026-12-10", "amount": "485.00", "image_ref": "apex_check_a.jpg"},
    {"receipt_id": "RCP-2008", "txn_id": "TXN-1008", "employee_id": "EMP-045", "vendor": "Apex Steakhouse", "receipt_date": "2026-12-10", "amount": "480.00", "image_ref": "apex_check_b.jpg"},
    {"receipt_id": "RCP-2010", "txn_id": "TXN-1010", "employee_id": "EMP-031", "vendor": "Summit Catering Co", "receipt_date": "2026-12-11", "amount": "2450.00", "image_ref": "summit_catering_2010.pdf"},
]


def main() -> None:
    csv_path = DATA_DIR / "card_transactions.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(TRANSACTIONS[0].keys()))
        writer.writeheader()
        writer.writerows(TRANSACTIONS)

    json_path = DATA_DIR / "submitted_receipts.json"
    json_path.write_text(json.dumps(RECEIPTS, indent=2) + "\n", encoding="utf-8")

    print(f"Generated {len(TRANSACTIONS)} corporate card transactions -> {csv_path.name}")
    print(f"Generated {len(RECEIPTS)} submitted employee receipts   -> {json_path.name}")


if __name__ == "__main__":
    main()
