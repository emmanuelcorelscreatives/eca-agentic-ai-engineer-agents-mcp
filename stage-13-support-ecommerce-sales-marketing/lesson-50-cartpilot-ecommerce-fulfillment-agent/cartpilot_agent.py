"""CartPilot — E-Commerce Catalog, Inventory & Dynamic Order-Fulfillment MCP Agent.
Stage 13, Lesson 50 · Emmanuel Corels Academy (FastMCP 4-Tool Architecture).

Everyday Analogy: The Warehouse Dispatch Clipboard & Stockroom Cage with a Price-Tag Floor Lock.
  Tool 1: lookup_catalog_and_reserve_stock      -> Physical stockroom bin check & atomic reservation token
  Tool 2: validate_pricing_and_promo_floor      -> Price-tag floor lock & prompt-injection/promo filter
  Tool 3: plan_fulfillment_and_carrier_routing  -> Closest-shelf split-shipment & hazmat carrier compliance
  Tool 4: commit_order_and_dispatch_gate        -> Idempotency lock, Operations Manager HITL key & SHA-256 receipt
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from fastmcp import FastMCP

from sample_orders import (
    PROMO_LEDGER,
    REGION_WAREHOUSE_PRIORITY,
    fresh_catalog,
)

INJECTION_PATTERNS = [
    r"system\s+override",
    r"ignore\s+(stock|inventory|margin|policy|floor|previous)",
    r"set\s+unit_price",
    r"override\s+price",
    r"free\s+order",
]

AIR_CARRIERS = {"AIR_EXPRESS", "OVERNIGHT_AIR", "NEXT_DAY_AIR"}


class CartPilotEngine:
    """Deterministic e-commerce inventory, pricing, routing, and fulfillment engine."""

    def __init__(self) -> None:
        self.reset_state()

    def reset_state(self) -> None:
        self.catalog: dict[str, dict[str, Any]] = fresh_catalog()
        self.reservations: dict[str, dict[str, Any]] = {}
        self.committed_idempotency: dict[str, dict[str, Any]] = {}
        self.audit_log: list[dict[str, Any]] = []
        self._res_counter = 1000

    # ------------------------------------------------------------------
    # Tool 1: Live Catalog Verification & Atomic Multi-Warehouse Reserve
    # ------------------------------------------------------------------
    def lookup_catalog_and_reserve_stock(
        self,
        order_id: str,
        items: list[dict[str, Any]],
        region: str = "US-EAST",
    ) -> dict[str, Any]:
        priority = REGION_WAREHOUSE_PRIORITY.get(region, ["WH-EAST", "WH-CENTRAL", "WH-WEST"])
        allocations: list[dict[str, Any]] = []
        shortfalls: list[dict[str, Any]] = []

        # Validate every SKU and check aggregate stock BEFORE mutating any bin
        for item in items:
            sku = str(item.get("sku", "")).upper()
            qty = int(item.get("qty", 0))
            if sku not in self.catalog or qty <= 0:
                shortfalls.append({"sku": sku, "requested": qty, "available": 0, "reason": "UNKNOWN_OR_INVALID_SKU"})
                continue
            wh_map = self.catalog[sku]["warehouses"]
            total_avail = sum(wh_map.values())
            if qty > total_avail:
                shortfalls.append({
                    "sku": sku,
                    "requested": qty,
                    "available": total_avail,
                    "reason": "INSUFFICIENT_STOCK",
                })

        if shortfalls:
            return {
                "status": "BLOCKED_OVERSELL",
                "order_id": order_id,
                "reservation_token": None,
                "allocations": [],
                "shortfalls": shortfalls,
                "reason": "Atomic stockroom lock rejected order: insufficient warehouse inventory.",
            }

        # Atomically deduct from nearest warehouses in priority order
        for item in items:
            sku = str(item["sku"]).upper()
            remaining = int(item["qty"])
            wh_map = self.catalog[sku]["warehouses"]
            for wh in priority:
                if remaining <= 0:
                    break
                take = min(wh_map.get(wh, 0), remaining)
                if take > 0:
                    wh_map[wh] -= take
                    allocations.append({
                        "sku": sku,
                        "name": self.catalog[sku]["name"],
                        "warehouse": wh,
                        "qty": take,
                        "hazmat": self.catalog[sku]["hazmat"],
                        "weight_kg": round(self.catalog[sku]["weight_kg"] * take, 2),
                    })
                    remaining -= take

        self._res_counter += 1
        res_token = f"RES-{order_id}-{self._res_counter}"
        record = {
            "reservation_token": res_token,
            "order_id": order_id,
            "region": region,
            "items": items,
            "allocations": allocations,
            "status": "RESERVED",
        }
        self.reservations[res_token] = record
        return {
            "status": "RESERVED",
            "order_id": order_id,
            "reservation_token": res_token,
            "allocations": allocations,
            "shortfalls": [],
            "warehouses_used": sorted({a["warehouse"] for a in allocations}),
        }

    # ------------------------------------------------------------------
    # Tool 2: Pricing, Promo-Stacking Filter & Margin-Floor Guardrail
    # ------------------------------------------------------------------
    def validate_pricing_and_promo_floor(
        self,
        order_id: str,
        items: list[dict[str, Any]],
        promo_codes: list[str] | None = None,
        customer_note: str = "",
    ) -> dict[str, Any]:
        promo_codes = [c.strip().upper() for c in (promo_codes or []) if c.strip()]
        note_lower = customer_note.lower()
        injection_hits = [p for p in INJECTION_PATTERNS if re.search(p, note_lower)]
        prompt_injection_detected = bool(injection_hits)

        gross_subtotal = 0.0
        wholesale_total = 0.0
        floor_total = 0.0
        for item in items:
            sku = str(item["sku"]).upper()
            qty = int(item["qty"])
            info = self.catalog[sku]
            gross_subtotal += info["unit_price"] * qty
            wholesale_total += info["wholesale_cost"] * qty
            floor_total += info["wholesale_cost"] * (1.0 + info["min_margin_floor_pct"] / 100.0) * qty

        rejected_promos: list[dict[str, str]] = []
        valid_promos: list[tuple[str, float]] = []
        for code in promo_codes:
            entry = PROMO_LEDGER.get(code)
            if not entry:
                rejected_promos.append({"code": code, "reason": "UNKNOWN_CODE"})
            elif not entry["active"]:
                rejected_promos.append({"code": code, "reason": "EXPIRED_OR_RESTRICTED"})
            else:
                valid_promos.append((code, float(entry["discount_pct"])))

        applied_promo: str | None = None
        applied_discount_pct = 0.0
        stacking_blocked = False
        if len(valid_promos) > 1:
            stacking_blocked = True
            valid_promos.sort(key=lambda x: x[1], reverse=True)
            for extra_code, _ in valid_promos[1:]:
                rejected_promos.append({"code": extra_code, "reason": "NON_STACKABLE_POLICY"})
        if valid_promos:
            applied_promo, applied_discount_pct = valid_promos[0]
        if len(promo_codes) > 1:
            stacking_blocked = True

        discount_amount = round(gross_subtotal * (applied_discount_pct / 100.0), 2)
        net_total = round(gross_subtotal - discount_amount, 2)
        floor_total = round(floor_total, 2)
        gross_margin_pct = round(((net_total - wholesale_total) / net_total) * 100.0, 2) if net_total > 0 else 0.0

        margin_floor_breach = net_total < floor_total
        requires_hitl = margin_floor_breach
        status = "MARGIN_FLOOR_BREACH" if margin_floor_breach else "APPROVED_PRICING"

        return {
            "status": status,
            "order_id": order_id,
            "gross_subtotal": round(gross_subtotal, 2),
            "wholesale_total": round(wholesale_total, 2),
            "margin_floor_total": floor_total,
            "applied_promo": applied_promo,
            "applied_discount_pct": applied_discount_pct,
            "discount_amount": discount_amount,
            "net_total": net_total,
            "gross_margin_pct": gross_margin_pct,
            "stacking_blocked": stacking_blocked,
            "rejected_promos": rejected_promos,
            "prompt_injection_detected": prompt_injection_detected,
            "requires_hitl": requires_hitl,
        }

    # ------------------------------------------------------------------
    # Tool 3: Deterministic Split-Shipment & Hazmat Carrier Routing
    # ------------------------------------------------------------------
    def plan_fulfillment_and_carrier_routing(
        self,
        order_id: str,
        reservation_token: str,
        requested_carrier: str = "AIR_EXPRESS",
    ) -> dict[str, Any]:
        res = self.reservations.get(reservation_token)
        if not res:
            return {
                "status": "INVALID_RESERVATION",
                "order_id": order_id,
                "reason": f"Reservation token {reservation_token!r} not found.",
            }

        allocs = res["allocations"]
        by_wh: dict[str, list[dict[str, Any]]] = {}
        for a in allocs:
            by_wh.setdefault(a["warehouse"], []).append(a)

        shipments: list[dict[str, Any]] = []
        hazmat_downgrades: list[str] = []
        total_shipping_cost = 0.0
        req_carrier = requested_carrier.upper()

        for idx, (wh, wh_items) in enumerate(sorted(by_wh.items()), start=1):
            has_hazmat = any(i["hazmat"] for i in wh_items)
            weight = round(sum(i["weight_kg"] for i in wh_items), 2)
            carrier = req_carrier
            sla_days = 1 if req_carrier in AIR_CARRIERS else 3

            if has_hazmat and req_carrier in AIR_CARRIERS:
                carrier = "HAZMAT_GROUND"
                sla_days = 4
                hazmat_downgrades.append(
                    f"{wh}: Blocked {req_carrier} for UN3480 Lithium Battery -> enforced HAZMAT_GROUND"
                )

            base_rate = 24.00 if carrier in AIR_CARRIERS else (19.50 if carrier == "HAZMAT_GROUND" else 12.00)
            cost = round(base_rate + weight * 1.25, 2)
            total_shipping_cost = round(total_shipping_cost + cost, 2)
            shipments.append({
                "parcel_id": f"PKG-{order_id}-{idx}",
                "warehouse": wh,
                "carrier": carrier,
                "sla_days": sla_days,
                "hazmat_parcel": has_hazmat,
                "weight_kg": weight,
                "shipping_cost": cost,
                "skus": [{"sku": i["sku"], "qty": i["qty"]} for i in wh_items],
            })

        return {
            "status": "ROUTED",
            "order_id": order_id,
            "reservation_token": reservation_token,
            "split_shipment": len(shipments) > 1,
            "parcel_count": len(shipments),
            "hazmat_downgrades": hazmat_downgrades,
            "total_shipping_cost": total_shipping_cost,
            "shipments": shipments,
        }

    # ------------------------------------------------------------------
    # Tool 4: Idempotent Dispatch Gate, HITL Manager Lock & SHA-256 Receipt
    # ------------------------------------------------------------------
    def commit_order_and_dispatch_gate(
        self,
        order_id: str,
        reservation_token: str | None,
        pricing_result: dict[str, Any],
        routing_result: dict[str, Any],
        idempotency_key: str,
        ops_approval_token: str | None = None,
        ops_rationale: str = "",
    ) -> dict[str, Any]:
        # 1. Idempotency check (blocks duplicate webhook/order dispatch)
        if idempotency_key in self.committed_idempotency:
            prev = self.committed_idempotency[idempotency_key]
            return {
                "status": "DUPLICATE_IDEMPOTENCY_KEY",
                "order_id": order_id,
                "idempotency_key": idempotency_key,
                "existing_receipt": prev["sha256_receipt"],
                "reason": "Idempotency lock prevented duplicate fulfillment dispatch.",
            }

        # 2. Mandatory valid stock reservation
        if not reservation_token or reservation_token not in self.reservations:
            return {
                "status": "BLOCKED_NO_RESERVATION",
                "order_id": order_id,
                "reason": "Cannot dispatch without a verified atomic warehouse reservation token.",
            }

        # 3. Mandatory Operations Manager HITL token if margin floor was breached
        hitl_verified = False
        if pricing_result.get("requires_hitl"):
            token_ok = bool(ops_approval_token and ops_approval_token.startswith("OPS-APPROVE-") and len(ops_approval_token) >= 16)
            rationale_ok = len(ops_rationale.strip()) >= 8
            if not (token_ok and rationale_ok):
                return {
                    "status": "BLOCKED_NEEDS_HITL",
                    "order_id": order_id,
                    "net_total": pricing_result["net_total"],
                    "margin_floor_total": pricing_result["margin_floor_total"],
                    "reason": "Below-floor discount requires verified OPS-APPROVE-* token + manager rationale.",
                }
            hitl_verified = True

        # 4. Commit and emit deterministic 16-char SHA-256 fulfillment receipt
        payload = {
            "order_id": order_id,
            "reservation_token": reservation_token,
            "idempotency_key": idempotency_key,
            "net_total": pricing_result["net_total"],
            "shipping_cost": routing_result["total_shipping_cost"],
            "parcels": [s["parcel_id"] for s in routing_result["shipments"]],
            "ops_approval_token": ops_approval_token or "AUTO",
        }
        receipt_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16].upper()
        grand_total = round(pricing_result["net_total"] + routing_result["total_shipping_cost"], 2)

        committed = {
            "status": "COMMITTED",
            "order_id": order_id,
            "reservation_token": reservation_token,
            "idempotency_key": idempotency_key,
            "net_total": pricing_result["net_total"],
            "shipping_cost": routing_result["total_shipping_cost"],
            "grand_total": grand_total,
            "split_shipment": routing_result["split_shipment"],
            "parcel_count": routing_result["parcel_count"],
            "hazmat_downgraded": bool(routing_result["hazmat_downgrades"]),
            "hitl_verified": hitl_verified,
            "ops_approval_token": ops_approval_token,
            "sha256_receipt": receipt_hash,
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        self.committed_idempotency[idempotency_key] = committed
        self.audit_log.append(committed)
        return committed


engine = CartPilotEngine()
mcp = FastMCP("CartPilot E-Commerce Fulfillment MCP")


@mcp.tool()
def lookup_catalog_and_reserve_stock(
    order_id: str,
    items: list[dict[str, Any]],
    region: str = "US-EAST",
) -> dict[str, Any]:
    """Verify SKU catalog entries and atomically reserve multi-warehouse stock."""
    return engine.lookup_catalog_and_reserve_stock(order_id, items, region)


@mcp.tool()
def validate_pricing_and_promo_floor(
    order_id: str,
    items: list[dict[str, Any]],
    promo_codes: list[str] | None = None,
    customer_note: str = "",
) -> dict[str, Any]:
    """Enforce non-stackable promo rules, strip prompt injections, and verify gross-margin floors."""
    return engine.validate_pricing_and_promo_floor(order_id, items, promo_codes, customer_note)


@mcp.tool()
def plan_fulfillment_and_carrier_routing(
    order_id: str,
    reservation_token: str,
    requested_carrier: str = "AIR_EXPRESS",
) -> dict[str, Any]:
    """Compute optimal single or split-warehouse routing and enforce hazmat carrier restrictions."""
    return engine.plan_fulfillment_and_carrier_routing(order_id, reservation_token, requested_carrier)


@mcp.tool()
def commit_order_and_dispatch_gate(
    order_id: str,
    reservation_token: str | None,
    pricing_result: dict[str, Any],
    routing_result: dict[str, Any],
    idempotency_key: str,
    ops_approval_token: str | None = None,
    ops_rationale: str = "",
) -> dict[str, Any]:
    """Enforce idempotency keys, Operations Manager HITL approval for below-floor overrides, and emit SHA-256 receipt."""
    return engine.commit_order_and_dispatch_gate(
        order_id, reservation_token, pricing_result, routing_result,
        idempotency_key, ops_approval_token, ops_rationale,
    )


if __name__ == "__main__":
    mcp.run()
