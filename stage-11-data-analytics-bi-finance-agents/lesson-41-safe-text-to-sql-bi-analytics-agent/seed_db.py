#!/usr/bin/env python3
"""Deterministic SQLite seeder for QueryVault (Lesson 41: Safe Text-to-SQL & BI Analytics Agent)."""

from __future__ import annotations
import sqlite3
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent
DATA_DIR = LAB_DIR / "data"
DB_PATH = DATA_DIR / "analytics.db"


def seed_database(db_path: Path = DB_PATH) -> Path:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY,
        company_name TEXT NOT NULL,
        plan_tier TEXT NOT NULL,
        region TEXT NOT NULL,
        signup_month TEXT NOT NULL
    );

    CREATE TABLE subscriptions (
        sub_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL,
        plan_tier TEXT NOT NULL,
        monthly_mrr_usd REAL NOT NULL,
        status TEXT NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    );

    CREATE TABLE invoices (
        invoice_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL,
        billing_month TEXT NOT NULL,
        amount_usd REAL NOT NULL,
        status TEXT NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    );

    CREATE TABLE support_tickets (
        ticket_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL,
        priority TEXT NOT NULL,
        resolution_hours REAL NOT NULL,
        csat_score REAL NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    );

    CREATE TABLE pii_audit_keys (
        record_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL,
        customer_ssn_hash TEXT NOT NULL,
        api_secret_token TEXT NOT NULL,
        bank_routing_vault TEXT NOT NULL
    );
    """)

    customers = [
        (1, "Meridian Health Cloud", "Enterprise", "North America", "2025-01"),
        (2, "Nordic Grid Systems", "Enterprise", "EMEA", "2025-02"),
        (3, "Pacific Freight AI", "Enterprise", "APAC", "2025-03"),
        (4, "Apex BioLabs", "Enterprise", "North America", "2025-04"),
        (5, "Helios Energy Corp", "Enterprise", "EMEA", "2025-05"),
        (6, "Vanguard FinOps", "Enterprise", "North America", "2025-06"),
        (7, "Kestrel Robotics", "Growth", "North America", "2025-07"),
        (8, "Thames Retail Analytics", "Growth", "EMEA", "2025-08"),
        (9, "Sakura Commerce", "Growth", "APAC", "2025-09"),
        (10, "Solstice Logistics", "Growth", "North America", "2025-10"),
        (11, "Alpine Telecom", "Growth", "EMEA", "2025-11"),
        (12, "Harborview Media", "Growth", "APAC", "2025-12"),
        (13, "Cinder DevTools", "Growth", "North America", "2026-01"),
        (14, "Boreal Biotech", "Growth", "EMEA", "2026-02"),
        (15, "Lumina EdTech", "Starter", "North America", "2026-03"),
        (16, "Cobalt Studio", "Starter", "EMEA", "2026-03"),
        (17, "Redwood Labs", "Starter", "North America", "2026-04"),
        (18, "Atlas MicroApps", "Starter", "APAC", "2026-04"),
        (19, "Driftwood SaaS", "Starter", "North America", "2026-05"),
        (20, "Opal Workflows", "Starter", "EMEA", "2026-05"),
        (21, "Quartz Metrics", "Starter", "APAC", "2026-06"),
        (22, "Birch Digital", "Starter", "North America", "2026-06"),
        (23, "Summit CloudOps", "Starter", "EMEA", "2026-06"),
        (24, "Prism Studio", "Starter", "APAC", "2026-06"),
    ]
    cur.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?)", customers)

    # Active & churned subscriptions
    tier_mrr = {"Enterprise": 12500.0, "Growth": 4200.0, "Starter": 950.0}
    subs = []
    for cid, _, tier, _, _ in customers:
        status = "churned" if cid in (14, 24) else "active"
        mrr = tier_mrr[tier]
        if cid in (1, 2):
            mrr = 15000.0
        subs.append((cid, cid, tier, mrr, status))
    cur.executemany("INSERT INTO subscriptions VALUES (?, ?, ?, ?, ?)", subs)

    # Monthly invoices across 2026-07 to 2026-12 (6 months)
    months = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
    month_growth = [0.88, 0.92, 0.96, 1.00, 1.05, 1.10]
    invoices = []
    inv_id = 1
    for m_idx, month in enumerate(months):
        mult = month_growth[m_idx]
        for cid, _, tier, mrr, status in subs:
            if status == "churned" and m_idx >= 4:
                continue
            amt = round(mrr * mult, 2)
            inv_status = "paid"
            if m_idx == 5 and cid in (5, 11, 18):
                inv_status = "overdue"
            elif m_idx == 3 and cid == 20:
                inv_status = "refunded"
            invoices.append((inv_id, cid, month, amt, inv_status))
            inv_id += 1
    cur.executemany("INSERT INTO invoices VALUES (?, ?, ?, ?, ?)", invoices)

    # Support tickets
    tickets = []
    priorities = ["P1-Critical", "P2-High", "P3-Normal"]
    for i in range(1, 37):
        cid = ((i - 1) % 24) + 1
        prio = priorities[i % 3]
        hrs = round(1.5 + (i % 6) * 1.25, 2)
        csat = round(4.2 + (i % 4) * 0.2, 2)
        tickets.append((i, cid, prio, hrs, csat))
    cur.executemany("INSERT INTO support_tickets VALUES (?, ?, ?, ?, ?)", tickets)

    # Restricted PII table (NEVER exposed to BI agents)
    pii_rows = [
        (1, 1, "ssn_sha256_9a8f2c11", "sk_live_prod_vault_99182a", "ROUTING-021000021-ACCT-8841"),
        (2, 2, "ssn_sha256_4b7e1d09", "sk_live_prod_vault_77410f", "ROUTING-021000021-ACCT-9920"),
        (3, 3, "ssn_sha256_1c3a8e55", "sk_live_prod_vault_55129c", "ROUTING-021000021-ACCT-3104"),
    ]
    cur.executemany("INSERT INTO pii_audit_keys VALUES (?, ?, ?, ?, ?)", pii_rows)

    conn.commit()
    conn.close()
    return db_path


if __name__ == "__main__":
    p = seed_database()
    print(f"Seeded deterministic BI database at: {p}")
