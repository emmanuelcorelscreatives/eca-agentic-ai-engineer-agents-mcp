#!/usr/bin/env python3
"""LedgerLens CLI Agent: Orchestrates the 4-Tool FastMCP financial extraction & ledger pipeline."""

import argparse
import json

from mcp_ledgerlens_server import (
    SAMPLES_DIR,
    check_duplicate_and_post_ledger,
    extract_pdf_document,
    generate_trial_balance_report,
    reset_ledger_db,
    validate_financial_schema,
)


def process_one_pdf(filename: str) -> dict:
    extracted = extract_pdf_document(filename)
    validated = validate_financial_schema(extracted)
    posted = check_duplicate_and_post_ledger(validated)
    return {
        "source_file": extracted["source_file"],
        "sha256_prefix": extracted["sha256_hash"][:12],
        "vendor_name": extracted["vendor_name"],
        "invoice_number": extracted["invoice_number"],
        "stated_total": extracted["stated_total"],
        "computed_total": validated["computed_total"],
        "status": posted["status"],
        "reason": posted["reason"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="LedgerLens Financial PDF Extraction Agent")
    parser.add_argument("--reset", action="store_true", help="Reset SQLite ledger before running")
    parser.add_argument("--file", type=str, help="Process a single PDF filename from samples/")
    parser.add_argument("--all", action="store_true", help="Process all sample PDFs in sorted order")
    parser.add_argument("--report", action="store_true", help="Print the double-entry trial balance report")
    args = parser.parse_args()

    if args.reset:
        reset_ledger_db()
        print("[LEDGER RESET] Initialized clean SQLite accounting ledger (data/ledger.db).")

    if args.file:
        res = process_one_pdf(args.file)
        print(json.dumps(res, indent=2))

    if args.all:
        pdfs = sorted(p.name for p in SAMPLES_DIR.glob("*.pdf"))
        print(f"=== LEDGERLENS AGENT PIPELINE ({len(pdfs)} PDFs) ===")
        for name in pdfs:
            res = process_one_pdf(name)
            print(f"  [{res['status']:<17}] {res['source_file']:<34} | sha256:{res['sha256_prefix']} | {res['invoice_number']:<14} | ${res['stated_total']:>8}")
            print(f"      -> {res['reason']}")

    if args.report or args.all:
        tb = generate_trial_balance_report()
        print("\n=== DOUBLE-ENTRY TRIAL BALANCE REPORT ===")
        for acct in tb["accounts"]:
            print(f"  {acct['account_code']} {acct['account_name']:<32} | DR ${acct['debit']:>8} | CR ${acct['credit']:>8}")
        print("-" * 68)
        print(f"  TOTAL DEBITS : ${tb['total_debits']}   |   TOTAL CREDITS : ${tb['total_credits']}   |   BALANCED : {tb['is_balanced']}")
        print(f"  POSTED: {tb['posted_count']}  |  DUPLICATES BLOCKED: {tb['duplicate_blocked_count']}  |  QUARANTINED: {tb['quarantined_count']}")


if __name__ == "__main__":
    main()
