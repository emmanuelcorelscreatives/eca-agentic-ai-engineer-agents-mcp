#!/usr/bin/env python3
"""8/8 Automated Pytest Suite for LedgerLens (Lesson 42)."""

from decimal import Decimal
from fastapi.testclient import TestClient

from generate_sample_pdfs import generate_all
from ledgerlens_agent import process_one_pdf
from ledgerlens_workbench import app
from mcp_ledgerlens_server import (
    extract_pdf_document,
    generate_trial_balance_report,
    reset_ledger_db,
    validate_financial_schema,
)


def setup_function() -> None:
    generate_all()
    reset_ledger_db()


def test_01_extract_real_pdf_and_sha256():
    doc = extract_pdf_document("inv_2026_1041_cloudcore.pdf")
    assert doc["vendor_name"] == "CloudCore Infrastructure LLC"
    assert doc["invoice_number"] == "INV-2026-1041"
    assert len(doc["sha256_hash"]) == 64
    assert len(doc["line_items"]) == 3


def test_02_decimal_schema_validation_passes_valid_invoice():
    doc = extract_pdf_document("inv_2026_1041_cloudcore.pdf")
    val = validate_financial_schema(doc)
    assert val["valid"] is True
    assert Decimal(val["computed_subtotal"]) == Decimal("1850.00")
    assert Decimal(val["computed_total"]) == Decimal("1998.00")
    assert val["discrepancy"] == "+0.00"


def test_03_valid_invoice_posts_balanced_double_entry():
    res = process_one_pdf("inv_2026_1041_cloudcore.pdf")
    assert res["status"] == "POSTED_TO_LEDGER"
    tb = generate_trial_balance_report()
    assert tb["is_balanced"] is True
    assert tb["total_debits"] == "1998.00"
    assert tb["total_credits"] == "1998.00"


def test_04_duplicate_invoice_is_blocked_by_idempotency():
    first = process_one_pdf("inv_2026_1041_cloudcore.pdf")
    dup = process_one_pdf("inv_2026_1042_duplicate.pdf")
    assert first["status"] == "POSTED_TO_LEDGER"
    assert dup["status"] == "DUPLICATE_BLOCKED"
    tb = generate_trial_balance_report()
    assert tb["posted_count"] == 1
    assert tb["duplicate_blocked_count"] == 1
    assert tb["total_credits"] == "1998.00"


def test_05_math_mismatch_invoice_is_quarantined():
    res = process_one_pdf("inv_2026_1043_math_mismatch.pdf")
    assert res["status"] == "QUARANTINE_REVIEW"
    assert "+100.00" in res["reason"]
    tb = generate_trial_balance_report()
    assert tb["quarantined_count"] == 1
    assert tb["total_debits"] == "0.00"


def test_06_receipt_posts_to_travel_expense():
    res = process_one_pdf("receipt_2026_881_travel.pdf")
    assert res["status"] == "POSTED_TO_LEDGER"
    tb = generate_trial_balance_report()
    assert tb["total_debits"] == "86.40"
    assert tb["total_credits"] == "86.40"


def test_07_full_batch_trial_balance_equals_2084_40():
    for name in [
        "inv_2026_1041_cloudcore.pdf",
        "inv_2026_1042_duplicate.pdf",
        "inv_2026_1043_math_mismatch.pdf",
        "receipt_2026_881_travel.pdf",
    ]:
        process_one_pdf(name)
    tb = generate_trial_balance_report()
    assert tb["is_balanced"] is True
    assert tb["total_debits"] == "2084.40"
    assert tb["total_credits"] == "2084.40"
    assert tb["posted_count"] == 2
    assert tb["duplicate_blocked_count"] == 1
    assert tb["quarantined_count"] == 1


def test_08_workbench_fastapi_endpoints_and_audit_trail():
    client = TestClient(app)
    r = client.post("/api/process-all")
    assert r.status_code == 200
    payload = r.json()
    assert payload["trial_balance"]["is_balanced"] is True
    assert payload["trial_balance"]["total_debits"] == "2084.40"
    assert len(payload["audit"]) == 4
    assert len(payload["quarantine"]) == 1
