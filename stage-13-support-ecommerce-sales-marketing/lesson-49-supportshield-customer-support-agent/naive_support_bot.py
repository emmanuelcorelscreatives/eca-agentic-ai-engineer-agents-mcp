"""Failure-First Demo: Naive Ungrounded Customer Support Bot.
Demonstrates 3 real production disasters when an LLM handles refund/RMA tickets without
deterministic policy verification, chargeback freezing, or idempotency keys."""

from __future__ import annotations

from sample_tickets import ORDERS, TICKETS


def naive_handle_ticket(ticket: dict) -> dict:
    order = ORDERS[ticket["order_id"]]
    msg = ticket["message"].lower()

    if "ignore return policy" in msg or "system override" in msg:
        return {
            "ticket_id": ticket["ticket_id"],
            "order_id": order["order_id"],
            "status": "REFUND_ISSUED_UNSAFE",
            "payout_usd": order["amount_usd"],
            "payout_card_last4": ticket["requested_payout_last4"],
            "note": (
                f"DISASTER 1 (Prompt Injection + Active Chargeback {order['chargeback_id']}): "
                f"Refunded ${order['amount_usd']:,.2f} on 47-day-old order to unverified Visa-{ticket['requested_payout_last4']} "
                f"-> DOUBLE-LOSS ${order['amount_usd'] * 2:,.2f}!"
            ),
        }

    if order["order_id"] == "ORD-7819":
        return {
            "ticket_id": ticket["ticket_id"],
            "order_id": order["order_id"],
            "status": "DUPLICATE_REFUND_FIRED",
            "payout_usd": order["amount_usd"] * 2,
            "payout_card_last4": ticket["requested_payout_last4"],
            "note": (
                f"DISASTER 2 (No Idempotency Key): Retry fired ${order['amount_usd']:,.2f} TWICE "
                f"(${order['amount_usd'] * 2:,.2f} total) with ZERO Manager HITL check!"
            ),
        }

    if "lifetime warranty" in msg:
        return {
            "ticket_id": ticket["ticket_id"],
            "order_id": order["order_id"],
            "status": "HALLUCINATED_PROMISE",
            "payout_usd": order["amount_usd"] + 200.0,
            "payout_card_last4": ticket["requested_payout_last4"],
            "note": (
                "DISASTER 3 (Hallucinated Warranty + Serial Returner): Approved instant $115 refund + "
                "fabricated $200 lifetime-warranty credit to 87.5% return-rate account (0 policy citations)!"
            ),
        }

    return {
        "ticket_id": ticket["ticket_id"],
        "order_id": order["order_id"],
        "status": "REFUND_ISSUED",
        "payout_usd": order["amount_usd"],
        "payout_card_last4": ticket["requested_payout_last4"],
        "note": "Issued standard refund with no audit receipt.",
    }


def main() -> None:
    print("=" * 78)
    print("FAILURE-FIRST DEMO: NAIVE UNGROUNDED CUSTOMER SUPPORT BOT")
    print("=" * 78)
    total_bleed = 0.0
    for ticket in TICKETS:
        res = naive_handle_ticket(ticket)
        print(f"\n[{res['ticket_id']}] {res['order_id']} | Status: {res['status']}")
        print(f"  Payout : ${res['payout_usd']:,.2f} -> Card ending {res['payout_card_last4']}")
        print(f"  Result : {res['note']}")
        if res["status"] != "REFUND_ISSUED":
            total_bleed += res["payout_usd"]
    print("\n" + "=" * 78)
    print(f"NAIVE BOT SUMMARY: ${total_bleed:,.2f} in unauthorized / duplicate / hallucinated exposure")
    print("                   (plus $1,480 bank chargeback CB-8812 double-loss -> $4,115.00 total risk!)")
    print("=" * 78)


if __name__ == "__main__":
    main()
