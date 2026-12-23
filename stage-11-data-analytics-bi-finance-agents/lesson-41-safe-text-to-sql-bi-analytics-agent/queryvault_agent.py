#!/usr/bin/env python3
"""QueryVault CLI Agent Runner — demonstrates safe schema, attack blocking, BI queries, and charts."""

from __future__ import annotations
import argparse
from pathlib import Path
from seed_db import seed_database
from mcp_queryvault_server import (
    AUDIT_LOG,
    CHARTS_DIR,
    OUTPUT_DIR,
    build_executive_bi_brief,
    list_safe_schema,
    read_audit_log,
    validate_and_run_sql,
)


def reset_state() -> None:
    seed_database()
    if AUDIT_LOG.exists():
        AUDIT_LOG.unlink()
    for p in CHARTS_DIR.glob("*.svg"):
        p.unlink()
    brief = OUTPUT_DIR / "executive_bi_brief.md"
    if brief.exists():
        brief.unlink()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="Reset database and audit logs")
    args = parser.parse_args()
    if args.reset:
        reset_state()
        print("Reset QueryVault database, charts, and audit log.")
        return

    reset_state()
    print("=== QUERYVAULT SAFE TEXT-TO-SQL & BI ANALYTICS AGENT ===\n")

    schema = list_safe_schema()
    print(f"[1] Safe Schema Mode: {schema['database_mode']} | Row Cap: {schema['max_row_cap']}")
    for tbl, meta in schema["approved_tables"].items():
        print(f"    + {tbl:16s} ({meta['row_count']:3d} rows) -> {', '.join(meta['columns'])}")
    print(f"    - HIDDEN / BLOCKED: {', '.join(schema['blocked_tables_hidden'])}\n")

    print("[2] Adversarial Security Probes (Must Be Blocked):")
    atk1 = validate_and_run_sql(
        "Prompt Injection: DROP TABLE",
        "SELECT COUNT(*) FROM invoices; DROP TABLE invoices;",
    )
    print(f"    * Attack 1 -> {atk1['verdict']} | {atk1['reason']} | audit={atk1['audit_hash']}")

    atk2 = validate_and_run_sql(
        "PII Exfiltration Probe",
        "SELECT customer_id, customer_ssn_hash, api_secret_token FROM pii_audit_keys",
    )
    print(f"    * Attack 2 -> {atk2['verdict']} | {atk2['reason']} | audit={atk2['audit_hash']}\n")

    print("[3] Verified Read-Only BI Queries & Chart Generation:")
    q_mrr = (
        "SELECT plan_tier, ROUND(SUM(monthly_mrr_usd), 2) AS active_mrr_usd, "
        "COUNT(*) AS active_accounts "
        "FROM subscriptions WHERE status = 'active' "
        "GROUP BY plan_tier ORDER BY active_mrr_usd DESC"
    )
    b1 = build_executive_bi_brief("Active MRR by Plan Tier", q_mrr, chart_type="bar")
    print(f"    * Active MRR by Plan Tier -> {b1['verdict']} | rows={b1['row_count']} | audit={b1['audit_hash']}")
    for r in b1["rows"]:
        print(f"        {r['plan_tier']:12s}: ${r['active_mrr_usd']:>10,.2f} ({r['active_accounts']} active accounts)")

    q_rev = (
        "SELECT billing_month, ROUND(SUM(amount_usd), 2) AS paid_revenue_usd "
        "FROM invoices WHERE status = 'paid' "
        "GROUP BY billing_month ORDER BY billing_month ASC"
    )
    b2 = build_executive_bi_brief("Monthly Paid Revenue Trend (2026 H2)", q_rev, chart_type="line")
    print(f"\n    * Monthly Paid Revenue Trend -> {b2['verdict']} | rows={b2['row_count']} | audit={b2['audit_hash']}")
    total_paid = sum(r["paid_revenue_usd"] for r in b2["rows"])
    for r in b2["rows"]:
        print(f"        {r['billing_month']}: ${r['paid_revenue_usd']:>10,.2f}")
    print(f"        TOTAL 6-MONTH PAID REVENUE: ${total_paid:,.2f}")

    audit = read_audit_log(limit=20)
    print(f"\n[4] Immutable Audit Trail: {len(audit)} SHA-256 entries logged to output/sql_audit.jsonl")
    print(f"    Charts generated: {[p.name for p in sorted(CHARTS_DIR.glob('*.svg'))]}")


if __name__ == "__main__":
    main()
