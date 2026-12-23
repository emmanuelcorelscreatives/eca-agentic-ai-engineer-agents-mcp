#!/usr/bin/env python3
"""CLI runner for ReconGuard's 4-Tool FastMCP Expense Reconciliation Pipeline."""

from __future__ import annotations

import argparse
from mcp_recon_server import (
    detect_expense_anomalies,
    generate_audit_reconciliation_report,
    ingest_and_match_expenses,
    route_reconciliation_decisions,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ReconGuard 4-Tool MCP reconciliation pipeline.")
    parser.add_argument("--reset", action="store_true", help="Reset SQLite database before running.")
    args = parser.parse_args()

    print("=== RECONGUARD 4-TOOL FASTMCP EXPENSE RECONCILIATION PIPELINE ===")
    step1 = ingest_and_match_expenses()
    print(
        f"[Tool 1] ingest_and_match_expenses  : {step1['total_transactions']} txns | "
        f"{step1['matched_count']} matched | {step1['unmatched_count']} unmatched | "
        f"Batch=${step1['batch_total_usd']}"
    )

    step2 = detect_expense_anomalies(step1["items"])
    print(
        f"[Tool 2] detect_expense_anomalies   : {step2['clean_count']} clean | "
        f"{step2['flagged_count']} flagged | IQR Fence=${step2['iqr_upper_fence_usd']}"
    )

    step3 = route_reconciliation_decisions(step2["items"], reset=args.reset)
    print(
        f"[Tool 3] route_reconciliation       : {step3['approved_count']} AUTO_APPROVED "
        f"(${step3['approved_total_usd']}) | {step3['quarantined_count']} QUARANTINED "
        f"(${step3['quarantined_total_usd']})"
    )

    print("-" * 82)
    for it in step2["items"]:
        status = "AUTO_APPROVED" if not it["anomalies"] else "QUARANTINED  "
        flags = ", ".join(it["anomalies"]) if it["anomalies"] else "CLEAN_MATCH"
        print(
            f"  [{status}] {it['txn_id']} | {it['vendor']:<25} | ${float(it['amount']):8.2f} | {flags}"
        )

    step4 = generate_audit_reconciliation_report()
    print("-" * 82)
    print(
        f"[Tool 4] Audit Report               : Approved=${step4['approved_total_usd']} | "
        f"Quarantined=${step4['quarantined_total_usd']} | Total=${step4['batch_total_usd']}"
    )
    print(
        f"[Hash Chain] {step4['audit_entries']} entries | "
        f"VALID={step4['chain_valid']} | Tip={step4['chain_tip_hash'][:16]}..."
    )


if __name__ == "__main__":
    main()
