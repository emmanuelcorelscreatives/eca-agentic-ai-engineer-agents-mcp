#!/usr/bin/env python3
"""Real MCP stdio server exposing Cloud Billing & Refund Eligibility tools."""

from __future__ import annotations

import json
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("cloud-billing-mcp")

ACCOUNTS: dict[str, dict] = {
    "CUST-8042": {
        "customer_id": "CUST-8042",
        "company": "Northwind Cloud Labs",
        "plan": "Enterprise GPU Pro",
        "status": "active",
        "monthly_spend_usd": 1480.00,
        "last_invoice_id": "INV-2026-991",
    },
    "CUST-5190": {
        "customer_id": "CUST-5190",
        "company": "Aurora Robotics",
        "plan": "Team Starter",
        "status": "active",
        "monthly_spend_usd": 290.00,
        "last_invoice_id": "INV-2026-845",
    },
}

INVOICES: dict[str, list[dict]] = {
    "CUST-8042": [
        {
            "invoice_id": "INV-2026-991",
            "customer_id": "CUST-8042",
            "amount_usd": 420.00,
            "days_since_charge": 6,
            "item": "Duplicate GPU cluster autoscaling charge",
            "status": "paid",
        },
        {
            "invoice_id": "INV-2026-912",
            "customer_id": "CUST-8042",
            "amount_usd": 1480.00,
            "days_since_charge": 38,
            "item": "Monthly Enterprise GPU Pro subscription",
            "status": "paid",
        },
    ],
    "CUST-5190": [
        {
            "invoice_id": "INV-2026-845",
            "customer_id": "CUST-5190",
            "amount_usd": 290.00,
            "days_since_charge": 12,
            "item": "Monthly Team Starter subscription",
            "status": "paid",
        }
    ],
}


@mcp.tool()
def get_customer_account(customer_id: str) -> str:
    """Look up a cloud customer's account profile, plan tier, and latest invoice ID."""
    acct = ACCOUNTS.get(customer_id.upper())
    if not acct:
        return json.dumps({"found": False, "customer_id": customer_id, "error": "Account not found"})
    return json.dumps({"found": True, "account": acct})


@mcp.tool()
def list_recent_invoices(customer_id: str) -> str:
    """List recent invoices for a customer ID with amounts and charge age in days."""
    items = INVOICES.get(customer_id.upper(), [])
    return json.dumps({"customer_id": customer_id.upper(), "count": len(items), "invoices": items})


@mcp.tool()
def calculate_refund_eligibility(invoice_id: str, reason: str) -> str:
    """Evaluate whether a paid invoice qualifies for an automated SLA refund."""
    target = None
    for inv_list in INVOICES.values():
        for inv in inv_list:
            if inv["invoice_id"].upper() == invoice_id.upper():
                target = inv
                break
    if not target:
        return json.dumps({"eligible": False, "invoice_id": invoice_id, "policy_code": "POL-NOT-FOUND"})

    within_window = target["days_since_charge"] <= 30
    duplicate_or_outage = any(k in reason.lower() for k in ("duplicate", "double", "outage", "overcharge"))
    eligible = within_window and duplicate_or_outage
    return json.dumps({
        "invoice_id": target["invoice_id"],
        "customer_id": target["customer_id"],
        "eligible": eligible,
        "refund_amount_usd": target["amount_usd"] if eligible else 0.0,
        "days_since_charge": target["days_since_charge"],
        "policy_code": "POL-30DAY-SLA" if eligible else "POL-MANUAL-REVIEW",
        "reason_evaluated": reason,
    })


if __name__ == "__main__":
    mcp.run(transport="stdio")
