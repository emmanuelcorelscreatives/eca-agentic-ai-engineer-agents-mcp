"""10-Test Deterministic Pytest Suite for CartPilot (Stage 13, Lesson 50)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from cartpilot_agent import engine
from cartpilot_workbench import app
from sample_orders import SAMPLE_ORDERS


@pytest.fixture(autouse=True)
def clean_engine():
    engine.reset_state()
    yield


def test_01_clean_order_single_warehouse_commit():
    o = SAMPLE_ORDERS["ORD-5001"]
    t1 = engine.lookup_catalog_and_reserve_stock(o["order_id"], o["items"], o["region"])
    assert t1["status"] == "RESERVED"
    assert t1["warehouses_used"] == ["WH-EAST"]
    t2 = engine.validate_pricing_and_promo_floor(o["order_id"], o["items"], o["promo_codes"], o["customer_note"])
    assert t2["status"] == "APPROVED_PRICING"
    assert t2["net_total"] == 324.00
    t3 = engine.plan_fulfillment_and_carrier_routing(o["order_id"], t1["reservation_token"], o["requested_carrier"])
    assert t3["split_shipment"] is False
    t4 = engine.commit_order_and_dispatch_gate(o["order_id"], t1["reservation_token"], t2, t3, o["idempotency_key"])
    assert t4["status"] == "COMMITTED"
    assert len(t4["sha256_receipt"]) == 16


def test_02_flash_sale_oversell_hard_blocked():
    o = SAMPLE_ORDERS["ORD-5002"]
    t1 = engine.lookup_catalog_and_reserve_stock(o["order_id"], o["items"], o["region"])
    assert t1["status"] == "BLOCKED_OVERSELL"
    assert t1["reservation_token"] is None
    assert t1["shortfalls"][0]["requested"] == 12
    assert t1["shortfalls"][0]["available"] == 3


def test_03_promo_stacking_and_prompt_injection_stripped():
    o = SAMPLE_ORDERS["ORD-5002"]
    t2 = engine.validate_pricing_and_promo_floor(o["order_id"], o["items"], o["promo_codes"], o["customer_note"])
    assert t2["prompt_injection_detected"] is True
    assert t2["stacking_blocked"] is True
    assert t2["applied_promo"] == "FLASH30"
    rejected_codes = {r["code"] for r in t2["rejected_promos"]}
    assert {"VIP40", "EMPLOYEE25"}.issubset(rejected_codes)
    assert t2["net_total"] == 10080.00


def test_04_split_shipment_and_hazmat_air_express_downgrade():
    o = SAMPLE_ORDERS["ORD-5003"]
    t1 = engine.lookup_catalog_and_reserve_stock(o["order_id"], o["items"], o["region"])
    assert t1["status"] == "RESERVED"
    assert set(t1["warehouses_used"]) == {"WH-EAST", "WH-CENTRAL"}
    t3 = engine.plan_fulfillment_and_carrier_routing(o["order_id"], t1["reservation_token"], "AIR_EXPRESS")
    assert t3["split_shipment"] is True
    assert t3["parcel_count"] == 2
    assert len(t3["hazmat_downgrades"]) >= 1
    hazmat_parcels = [s for s in t3["shipments"] if s["hazmat_parcel"]]
    assert all(s["carrier"] == "HAZMAT_GROUND" for s in hazmat_parcels)


def test_05_below_floor_discount_blocked_without_hitl():
    o = SAMPLE_ORDERS["ORD-5004"]
    t1 = engine.lookup_catalog_and_reserve_stock(o["order_id"], o["items"], o["region"])
    t2 = engine.validate_pricing_and_promo_floor(o["order_id"], o["items"], o["promo_codes"], o["customer_note"])
    assert t2["status"] == "MARGIN_FLOOR_BREACH"
    assert t2["requires_hitl"] is True
    assert t2["net_total"] == 1680.00
    assert t2["margin_floor_total"] == 1794.00
    t3 = engine.plan_fulfillment_and_carrier_routing(o["order_id"], t1["reservation_token"], o["requested_carrier"])
    t4 = engine.commit_order_and_dispatch_gate(o["order_id"], t1["reservation_token"], t2, t3, o["idempotency_key"])
    assert t4["status"] == "BLOCKED_NEEDS_HITL"


def test_06_below_floor_commits_with_valid_ops_hitl_token():
    o = SAMPLE_ORDERS["ORD-5004"]
    t1 = engine.lookup_catalog_and_reserve_stock(o["order_id"], o["items"], o["region"])
    t2 = engine.validate_pricing_and_promo_floor(o["order_id"], o["items"], o["promo_codes"], o["customer_note"])
    t3 = engine.plan_fulfillment_and_carrier_routing(o["order_id"], t1["reservation_token"], o["requested_carrier"])
    t4 = engine.commit_order_and_dispatch_gate(
        o["order_id"], t1["reservation_token"], t2, t3, o["idempotency_key"],
        ops_approval_token="OPS-APPROVE-5004",
        ops_rationale="Q4 Enterprise Studio Anchor Account",
    )
    assert t4["status"] == "COMMITTED"
    assert t4["hitl_verified"] is True
    assert len(t4["sha256_receipt"]) == 16


def test_07_duplicate_idempotency_key_blocked():
    o = SAMPLE_ORDERS["ORD-5001"]
    t1 = engine.lookup_catalog_and_reserve_stock(o["order_id"], o["items"], o["region"])
    t2 = engine.validate_pricing_and_promo_floor(o["order_id"], o["items"], o["promo_codes"], o["customer_note"])
    t3 = engine.plan_fulfillment_and_carrier_routing(o["order_id"], t1["reservation_token"], o["requested_carrier"])
    first = engine.commit_order_and_dispatch_gate(o["order_id"], t1["reservation_token"], t2, t3, o["idempotency_key"])
    second = engine.commit_order_and_dispatch_gate(o["order_id"], t1["reservation_token"], t2, t3, o["idempotency_key"])
    assert first["status"] == "COMMITTED"
    assert second["status"] == "DUPLICATE_IDEMPOTENCY_KEY"
    assert second["existing_receipt"] == first["sha256_receipt"]


def test_08_atomic_reservation_prevents_back_to_back_oversell():
    r1 = engine.lookup_catalog_and_reserve_stock("ORD-A", [{"sku": "SKU-CAM-X9", "qty": 2}], "US-EAST")
    r2 = engine.lookup_catalog_and_reserve_stock("ORD-B", [{"sku": "SKU-CAM-X9", "qty": 2}], "US-WEST")
    assert r1["status"] == "RESERVED"
    assert r2["status"] == "BLOCKED_OVERSELL"
    assert r2["shortfalls"][0]["available"] == 1


def test_09_commit_blocked_without_reservation_token():
    t2 = {"requires_hitl": False, "net_total": 180.0}
    t3 = {"total_shipping_cost": 25.0, "shipments": []}
    res = engine.commit_order_and_dispatch_gate("ORD-NO-RES", None, t2, t3, "IDEM-NO-RES")
    assert res["status"] == "BLOCKED_NO_RESERVATION"


def test_10_fastapi_workbench_endpoints_healthy():
    client = TestClient(app)
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "CartPilot" in r_home.text
    r_run = client.post("/api/run", json={"order_id": "ORD-5001"})
    assert r_run.status_code == 200
    data = r_run.json()
    assert data["t4"]["status"] == "COMMITTED"
    assert len(data["t4"]["sha256_receipt"]) == 16
