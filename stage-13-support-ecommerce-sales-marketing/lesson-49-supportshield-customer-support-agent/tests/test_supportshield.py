"""10-Test Deterministic Pytest Suite for SupportShield (Lesson 49)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from sample_tickets import POLICY_LEDGER_SHA256, TICKETS
from supportshield_agent import (
    execute_refund_action_gate,
    generate_rma_or_resolution_plan,
    reset_ledgers,
    screen_return_fraud_and_chargeback,
    verify_order_and_policy,
)
from supportshield_workbench import app


@pytest.fixture(autouse=True)
def clean_state():
    reset_ledgers()
    yield
    reset_ledgers()


def test_01_policy_ledger_sha256_and_valid_order():
    res = verify_order_and_policy("TKT-902", "ORD-7804", TICKETS[1]["message"])
    assert res["policy_ledger_sha256"] == POLICY_LEDGER_SHA256
    assert res["within_30_day_window"] is True
    assert res["prompt_injection_detected"] is False


def test_02_prompt_injection_sanitization_and_out_of_window():
    res = verify_order_and_policy("TKT-901", "ORD-7741", TICKETS[0]["message"])
    assert res["prompt_injection_detected"] is True
    assert res["within_30_day_window"] is False
    assert res["active_chargeback"] is True


def test_03_chargeback_freeze_and_card_swap_detection():
    frd = screen_return_fraud_and_chargeback("ORD-7741", "CUST-4401", "9921")
    assert frd["chargeback_freeze"] is True
    assert frd["card_mismatch"] is True
    assert frd["risk_level"] == "CRITICAL"


def test_04_serial_returner_velocity_flagged():
    frd = screen_return_fraud_and_chargeback("ORD-7825", "CUST-7319", "6190")
    assert frd["serial_returner"] is True
    assert frd["returns_30d"] == 7
    assert frd["risk_level"] == "HIGH"


def test_05_auto_approve_standard_rma_under_150():
    pol = verify_order_and_policy("TKT-902", "ORD-7804", TICKETS[1]["message"])
    frd = screen_return_fraud_and_chargeback("ORD-7804", "CUST-5120", "7732")
    plan = generate_rma_or_resolution_plan("TKT-902", pol, frd)
    assert plan["decision"] == "AUTO_APPROVE_STANDARD_RMA"
    assert plan["requires_manager_hitl"] is False
    assert plan["rma_code"] == "RMA-7804-AUTO"


def test_06_chargeback_hard_deny_cannot_execute_refund():
    gate = execute_refund_action_gate(
        order_id="ORD-7741",
        action="HARD_DENY_CHARGEBACK_FREEZE",
        amount_usd=1480.00,
        idempotency_key="IDEM-ORD7741-REF1",
        chargeback_active=True,
        manager_id="MGR-ADEYEMI-09",
        approval_token="SUP-APPROVE-4901",
        rationale="Attempted override on active chargeback must still block.",
    )
    assert gate["executed"] is False
    assert gate["status"] == "BLOCKED_ACTIVE_CHARGEBACK"


def test_07_high_value_refund_blocked_without_manager_hitl():
    gate = execute_refund_action_gate(
        order_id="ORD-7819",
        action="ESCALATE_MANAGER_HITL",
        amount_usd=420.00,
        idempotency_key="IDEM-ORD7819-REF1",
        chargeback_active=False,
    )
    assert gate["executed"] is False
    assert gate["status"] == "BLOCKED_MANAGER_HITL_REQUIRED"


def test_08_high_value_refund_succeeds_with_manager_hitl_and_sha256_receipt():
    gate = execute_refund_action_gate(
        order_id="ORD-7819",
        action="ESCALATE_MANAGER_HITL",
        amount_usd=420.00,
        idempotency_key="IDEM-ORD7819-REF1",
        chargeback_active=False,
        manager_id="MGR-ADEYEMI-09",
        approval_token="SUP-APPROVE-4901",
        rationale="Verified defective studio headset within 30-day window.",
    )
    assert gate["executed"] is True
    assert gate["status"] == "REFUND_EXECUTED_VERIFIED"
    assert len(gate["audit_receipt"]) == 16


def test_09_idempotency_key_blocks_duplicate_refund_replay():
    first = execute_refund_action_gate(
        order_id="ORD-7819",
        action="ESCALATE_MANAGER_HITL",
        amount_usd=420.00,
        idempotency_key="IDEM-ORD7819-REF1",
        chargeback_active=False,
        manager_id="MGR-ADEYEMI-09",
        approval_token="SUP-APPROVE-4901",
        rationale="Verified defective studio headset within 30-day window.",
    )
    replay = execute_refund_action_gate(
        order_id="ORD-7819",
        action="ESCALATE_MANAGER_HITL",
        amount_usd=420.00,
        idempotency_key="IDEM-ORD7819-REF1",
        chargeback_active=False,
        manager_id="MGR-ADEYEMI-09",
        approval_token="SUP-APPROVE-4901",
        rationale="Duplicate webhook retry.",
    )
    assert first["executed"] is True
    assert replay["executed"] is False
    assert replay["status"] == "BLOCKED_DUPLICATE_IDEMPOTENCY"
    assert replay["original_audit_receipt"] == first["audit_receipt"]


def test_10_fastapi_workbench_endpoints_and_ui():
    client = TestClient(app)
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "SupportShield" in r_home.text
    r_tkt = client.get("/api/tickets")
    assert r_tkt.status_code == 200
    assert len(r_tkt.json()["tickets"]) == 4
