#!/usr/bin/env python3
"""Create the local read-only ops_incidents.db SQLite database for Lesson 7."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "ops_incidents.db"

def main():
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE incidents (
            id TEXT PRIMARY KEY,
            service TEXT NOT NULL,
            severity TEXT NOT NULL,
            status TEXT NOT NULL,
            summary TEXT NOT NULL,
            opened_at TEXT NOT NULL
        )
    """)
    rows = [
        ("INC-2041", "payments-api", "P1", "OPEN", "p95 latency spiked to 842ms with 503 errors", "2026-12-21 14:10 UTC"),
        ("INC-2044", "checkout-worker", "P1", "OPEN", "Retry queue backlog exceeded 1200 jobs", "2026-12-21 14:22 UTC"),
        ("INC-2039", "auth-gateway", "P2", "RESOLVED", "Brief TLS handshake timeout on edge-2", "2026-12-21 11:05 UTC"),
        ("INC-2042", "billing-cron", "P3", "OPEN", "Nightly invoice PDF export delayed 18m", "2026-12-21 12:30 UTC"),
    ]
    cur.executemany("INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?)", rows)
    conn.commit()
    conn.close()
    print(f"Created {DB_PATH.name} with {len(rows)} incident records.")

if __name__ == "__main__":
    main()
