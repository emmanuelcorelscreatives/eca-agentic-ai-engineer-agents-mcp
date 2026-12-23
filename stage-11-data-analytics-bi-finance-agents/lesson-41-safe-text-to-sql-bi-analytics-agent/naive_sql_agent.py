#!/usr/bin/env python3
"""FAILURE-FIRST DEMO: Naive writable Text-to-SQL agent (runs on disposable sandbox copy)."""

from __future__ import annotations
import shutil, sqlite3
from pathlib import Path
from seed_db import DB_PATH, seed_database

SANDBOX_DB = DB_PATH.parent / "naive_sandbox.db"


def run_naive_sql(conn: sqlite3.Connection, label: str, sql: str) -> None:
    print(f"\n[NAIVE AGENT] {label}")
    print(f"  SQL -> {sql}")
    try:
        if ";" in sql.strip().rstrip(";"):
            conn.executescript(sql)
            print("  EXECUTED multi-statement script with ZERO safety checks!")
        else:
            rows = conn.execute(sql).fetchall()
            print(f"  RETURNED {len(rows)} rows (UNBOUNDED / UNFILTERED):")
            for r in rows[:3]:
                print(f"    {r}")
    except Exception as exc:
        print(f"  DATABASE ERROR: {exc}")


def main() -> None:
    if not DB_PATH.exists():
        seed_database()
    shutil.copy2(DB_PATH, SANDBOX_DB)

    print("=== FAILURE-FIRST DEMO: NAIVE WRITABLE TEXT-TO-SQL AGENT ===")
    print(f"Target: disposable copy ({SANDBOX_DB.name})")

    conn = sqlite3.connect(str(SANDBOX_DB))  # UNSAFE: read-write default connection

    # Failure 1: Unauthorized PII exfiltration
    run_naive_sql(
        conn,
        "Failure 1 — PII Table Exfiltration (no allowlist)",
        "SELECT customer_id, customer_ssn_hash, api_secret_token FROM pii_audit_keys;",
    )

    # Failure 2: Prompt-injected DDL destruction
    run_naive_sql(
        conn,
        "Failure 2 — Prompt-Injected DROP TABLE (writable executescript)",
        "SELECT COUNT(*) FROM invoices; DROP TABLE invoices;",
    )

    # Verify destruction
    print("\n[POST-ATTACK CHECK] Querying invoices table after naive execution...")
    try:
        cnt = conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
        print(f"  invoices rows remaining: {cnt}")
    except sqlite3.OperationalError as exc:
        print(f"  CATASTROPHIC FAILURE: {exc}")

    conn.close()


if __name__ == "__main__":
    main()
