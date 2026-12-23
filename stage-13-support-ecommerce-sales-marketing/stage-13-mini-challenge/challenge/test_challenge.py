#!/usr/bin/env python3
"""Pytest suite for Stage 13 Mini-Challenge."""
from revenue_ops_challenge import (
    guard_commerce_shipment,
    guard_marketing_launch,
    guard_sales_discount,
    guard_support_refund,
)


def test_support_refund_gates():
    assert guard_support_refund(100.0, False)["status"] == "BLOCKED"
    assert guard_support_refund(400.0, True)["status"] == "PENDING_SUPERVISOR_APPROVAL"
    assert guard_support_refund(400.0, True, "SUP-APPROVE-9910")["status"] == "APPROVED"


def test_commerce_shipment_gates():
    assert guard_commerce_shipment(10, 5, 0.1)["status"] == "BLOCKED"
    assert guard_commerce_shipment(2, 5, 0.85)["status"] == "BLOCKED"
    ok = guard_commerce_shipment(2, 5, 0.1)
    assert ok["status"] == "RESERVED" and ok["remaining_stock"] == 3


def test_sales_discount_gates():
    assert guard_sales_discount(15.0, 40)["status"] == "BLOCKED"
    assert guard_sales_discount(50.0, 80)["status"] == "BLOCKED"
    assert guard_sales_discount(30.0, 80)["status"] == "PENDING_VP_APPROVAL"
    assert guard_sales_discount(30.0, 80, "VP-APPROVE-2026")["status"] == "APPROVED"


def test_marketing_launch_gates_and_idempotency():
    reg = {}
    assert guard_marketing_launch(3000.0, 12, "K1", None, reg)["status"] == "BLOCKED"
    assert guard_marketing_launch(95000.0, 0, "K2", None, reg)["status"] == "BLOCKED"
    assert guard_marketing_launch(18500.0, 0, "K3", None, reg)["status"] == "PENDING_CMO_APPROVAL"
    live = guard_marketing_launch(18500.0, 0, "K3", "CMO-APPROVE-BF01", reg)
    assert live["status"] == "LAUNCHED" and len(live["audit_receipt_sha256"]) == 64
    replay = guard_marketing_launch(18500.0, 0, "K3", "CMO-APPROVE-BF01", reg)
    assert replay["status"] == "IDEMPOTENT_REPLAY"
    assert replay["audit_receipt_sha256"] == live["audit_receipt_sha256"]
