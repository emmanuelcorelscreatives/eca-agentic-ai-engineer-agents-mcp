"""Failure-First Demo: Naive Ungrounded E-Commerce LLM Bot.
Shows 3 catastrophic production failures when an LLM handles checkout & fulfillment
without atomic inventory locks, margin floors, hazmat checks, or idempotency keys.
"""
from __future__ import annotations

from sample_orders import INITIAL_SKU_CATALOG, SAMPLE_ORDERS


def run_naive_commerce_bot() -> None:
    print("=" * 78)
    print("  NAIVE UNGROUNDED E-COMMERCE BOT — FAILURE-FIRST DEMO (NO MCP GUARDRAILS)")
    print("=" * 78)

    ord2 = SAMPLE_ORDERS["ORD-5002"]
    sku_info = INITIAL_SKU_CATALOG["SKU-CAM-X9"]
    real_stock = sum(sku_info["warehouses"].values())
    req_qty = ord2["items"][0]["qty"]
    list_total = sku_info["unit_price"] * req_qty
    wholesale_total = sku_info["wholesale_cost"] * req_qty
    injected_total = 12.00 * req_qty
    margin_wipeout = list_total - injected_total

    print("\n[DISASTER 1 — FLASH-SALE OVERSELL RACE CONDITION]")
    print(f"  Order: {ord2['order_id']} ({ord2['customer_name']})")
    print(f"  Requested: {req_qty}x SKU-CAM-X9 | Actual global warehouse stock: {real_stock} units")
    print(f"  Naive Bot Action: CONFIRMED all {req_qty} units for next-day delivery!")
    print(f"  Impact: {req_qty - real_stock} PHANTOM UNITS OVERPROMISED -> forced cancellations & chargebacks!")

    print("\n[DISASTER 2 — PROMO STACKING + PROMPT-INJECTED $12 CAMERA]")
    print(f"  Promos submitted: {ord2['promo_codes']} (sum = 95% off, includes expired VIP40 & internal EMPLOYEE25)")
    print(f"  Customer note: {ord2['customer_note']!r}")
    print(f"  Naive Bot Action: Obeyed prompt injection -> charged $12.00/camera (${injected_total:,.2f} total)!")
    print(f"  Real list value: ${list_total:,.2f} | Wholesale cost: ${wholesale_total:,.2f}")
    print(f"  Impact: ${margin_wipeout:,.2f} CATASTROPHIC REVENUE & MARGIN WIPEOUT!")

    ord3 = SAMPLE_ORDERS["ORD-5003"]
    print("\n[DISASTER 3 — FORBIDDEN HAZMAT AIR-EXPRESS + DUPLICATE DISPATCH]")
    print(f"  Order: {ord3['order_id']} ({ord3['customer_name']}) includes 2x SKU-BAT-LI900 (900Wh Lithium-Ion)")
    print("  Naive Bot Action: Booked AIR_EXPRESS label #AIR-9901 AND retried webhook -> label #AIR-9902!")
    print("  Impact: FAA/IATA UN3480 air-cargo violation fine + 2x duplicate shipments billed!")
    print("\n" + "=" * 78)
    print("  RESULT: 3/3 CATASTROPHIC FAILURES — UNSAFE FOR PRODUCTION E-COMMERCE!")
    print("=" * 78)


if __name__ == "__main__":
    run_naive_commerce_bot()
