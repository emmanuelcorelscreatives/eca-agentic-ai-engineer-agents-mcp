"""Automated 8-test pytest suite for ReconGuard (Lesson 43)."""

from __future__ import annotations

import sqlite3
from decimal import Decimal
from fastapi.testclient import TestClient

from mcp_recon_server import (
    detect_expense_anomalies,
    generate_audit_reconciliation_report,
    ingest_and_match_expenses,
    route_reconciliation_decisions,
)
from reconguard_workbench import app


def test_01_ingest_exact_decimal_matching():
    res = ingest_and_match_expenses()
    assert res["total_transactions"] == 10
    assert res["matched_count"] == 9
    assert res["unmatched_count"] == 1
    assert Decimal(res["batch_total_usd"]) == Decimal("6595.00")


def test_02_detect_duplicate_reimbursement():
    s1 = ingest_and_match_expenses()
    s2 = detect_expense_anomalies(s1["items"])
    by_id = {it["txn_id"]: it for it in s2["items"]}
    assert any("DUPLICATE_REIMBURSEMENT" in f for f in by_id["TXN-1006"]["anomalies"])
    assert by_id["TXN-1003"]["anomalies"] == []


def test_03_detect_split_transaction_structuring():
    s1 = ingest_and_match_expenses()
    s2 = detect_expense_anomalies(s1["items"])
    by_id = {it["txn_id"]: it for it in s2["items"]}
    assert any("SPLIT_STRUCTURING" in f for f in by_id["TXN-1007"]["anomalies"])
    assert any("SPLIT_STRUCTURING" in f for f in by_id["TXN-1008"]["anomalies"])


def test_04_detect_unreceipted_weekend_luxury_policy_violation():
    s1 = ingest_and_match_expenses()
    s2 = detect_expense_anomalies(s1["items"])
    by_id = {it["txn_id"]: it for it in s2["items"]}
    flags = by_id["TXN-1009"]["anomalies"]
    assert "MISSING_RECEIPT" in flags
    assert "WEEKEND_POLICY_VIOLATION" in flags
    assert any("BANNED_CATEGORY" in f for f in flags)


def test_05_detect_statistical_outlier():
    s1 = ingest_and_match_expenses()
    s2 = detect_expense_anomalies(s1["items"])
    by_id = {it["txn_id"]: it for it in s2["items"]}
    assert any("STATISTICAL_OUTLIER" in f for f in by_id["TXN-1010"]["anomalies"])


def test_06_route_decisions_and_verify_hash_chain(tmp_path):
    db = tmp_path / "test_recon.db"
    s1 = ingest_and_match_expenses()
    s2 = detect_expense_anomalies(s1["items"])
    s3 = route_reconciliation_decisions(s2["items"], reset=True, db_path=str(db))
    assert s3["approved_count"] == 5
    assert s3["approved_total_usd"] == "1000.00"
    assert s3["quarantined_count"] == 5
    assert s3["quarantined_total_usd"] == "5595.00"

    report = generate_audit_reconciliation_report(db_path=str(db))
    assert report["chain_valid"] is True
    assert report["audit_entries"] == 10
    assert report["batch_total_usd"] == "6595.00"


def test_07_tamper_detection_breaks_sha256_hash_chain(tmp_path):
    db = tmp_path / "tamper_recon.db"
    s1 = ingest_and_match_expenses()
    s2 = detect_expense_anomalies(s1["items"])
    route_reconciliation_decisions(s2["items"], reset=True, db_path=str(db))

    conn = sqlite3.connect(db)
    conn.execute("UPDATE audit_trail SET amount = '291.00' WHERE seq = 3")
    conn.commit()
    conn.close()

    report = generate_audit_reconciliation_report(db_path=str(db))
    assert report["chain_valid"] is False
    assert report["broken_seq"] == 3


def test_08_fastapi_workbench_endpoints():
    client = TestClient(app)
    r_post = client.post("/api/reconcile")
    assert r_post.status_code == 200
    data = r_post.json()
    assert data["report"]["approved_total_usd"] == "1000.00"
    assert data["report"]["quarantined_total_usd"] == "5595.00"
    assert data["report"]["chain_valid"] is True

    r_html = client.get("/")
    assert r_html.status_code == 200
    assert "Recon" in r_html.text
