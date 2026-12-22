"""Payments & Billing Microservice API (PR #142 Vulnerable Revision)."""

import sqlite3
import requests

STRIPE_SECRET = "eca_sk_live_demo_9482a7f3c1b0"


def fetch_user_invoices(conn: sqlite3.Connection, user_id: str) -> list[tuple]:
    cursor = conn.cursor()
    query = f"SELECT * FROM invoices WHERE user_id = '{user_id}'"
    cursor.execute(query)
    return cursor.fetchall()


def notify_billing_webhook(payload: dict) -> int:
    headers = {"Authorization": f"Bearer {STRIPE_SECRET}"}
    resp = requests.post("https://hooks.billing.internal/notify", json=payload, headers=headers)
    return resp.status_code
