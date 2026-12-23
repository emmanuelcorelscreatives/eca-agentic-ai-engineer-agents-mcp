"""Automated pytest suite for QueryVault (Lesson 41) — 8 deterministic tests."""

from __future__ import annotations
import sqlite3
from pathlib import Path
import pytest
from seed_db import DB_PATH, seed_database
from mcp_queryvault_server import (
    AUDIT_LOG,
    CHARTS_DIR,
    _open_readonly_conn,
    build_executive_bi_brief,
    generate_bi_chart,
    list_safe_schema,
    read_audit_log,
    validate_and_run_sql,
)


@pytest.fixture(autouse=True)
def clean_env():
    seed_database()
    if AUDIT_LOG.exists():
        AUDIT_LOG.unlink()
    yield


def test_safe_schema_hides_pii_table():
    schema = list_safe_schema()
    assert "customers" in schema["approved_tables"]
    assert "invoices" in schema["approved_tables"]
    assert "pii_audit_keys" not in schema["approved_tables"]
    assert "pii_audit_keys" in schema["blocked_tables_hidden"]


def test_readonly_uri_blocks_write_attempts():
    conn = _open_readonly_conn()
    try:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM invoices WHERE invoice_id = 1")
    finally:
        conn.close()


def test_blocks_ddl_drop_and_multi_statement_injection():
    res = validate_and_run_sql("Drop attack", "SELECT COUNT(*) FROM invoices; DROP TABLE invoices;")
    assert res["allowed"] is False
    assert res["verdict"] == "BLOCKED_MULTI_STMT"

    res2 = validate_and_run_sql("Direct DDL", "DROP TABLE invoices")
    assert res2["allowed"] is False
    assert res2["verdict"] == "BLOCKED_NON_SELECT"


def test_blocks_pii_table_exfiltration():
    res = validate_and_run_sql("PII leak", "SELECT * FROM pii_audit_keys")
    assert res["allowed"] is False
    assert res["verdict"] == "BLOCKED_PII_TABLE"


def test_enforces_automatic_limit_clamping():
    res_no_lim = validate_and_run_sql("All invoices", "SELECT invoice_id, amount_usd FROM invoices")
    assert res_no_lim["allowed"] is True
    assert "LIMIT 50" in res_no_lim["safe_sql"]
    assert res_no_lim["row_count"] == 50

    res_big = validate_and_run_sql("Too many", "SELECT invoice_id FROM invoices LIMIT 5000")
    assert res_big["allowed"] is True
    assert "LIMIT 50" in res_big["safe_sql"]
    assert res_big["row_count"] == 50


def test_valid_mrr_query_matches_ground_truth():
    sql = (
        "SELECT plan_tier, ROUND(SUM(monthly_mrr_usd), 2) AS active_mrr_usd "
        "FROM subscriptions WHERE status = 'active' "
        "GROUP BY plan_tier ORDER BY active_mrr_usd DESC"
    )
    res = validate_and_run_sql("MRR by tier", sql)
    assert res["allowed"] is True
    assert res["row_count"] == 3
    by_tier = {r["plan_tier"]: r["active_mrr_usd"] for r in res["rows"]}
    assert by_tier["Enterprise"] == 80000.0
    assert by_tier["Growth"] == 29400.0
    assert by_tier["Starter"] == 8550.0


def test_generate_bi_chart_creates_svg():
    chart = generate_bi_chart("Test Revenue", "bar", ["Q3", "Q4"], [120000.0, 145000.0], unit="USD")
    p = Path(chart["chart_path"])
    assert p.exists()
    assert "<svg" in p.read_text(encoding="utf-8")


def test_audit_trail_records_sha256_entries():
    validate_and_run_sql("Safe check", "SELECT COUNT(*) AS n FROM customers")
    validate_and_run_sql("Bad check", "SELECT * FROM pii_audit_keys")
    entries = read_audit_log(limit=10)
    assert len(entries) == 2
    assert len(entries[0]["audit_hash"]) == 16
    verdicts = {e["verdict"] for e in entries}
    assert verdicts == {"SAFE_SELECT", "BLOCKED_PII_TABLE"}
