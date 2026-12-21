#!/usr/bin/env python3
"""Deterministic rule-based order lookup workflow (fixed steps, zero reasoning)."""

import json
import sys
from pathlib import Path

CYAN = "\033[96m"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BOLD = "\033[1m"
RESET = "\033[0m"


def load_orders() -> dict:
    data_path = Path(__file__).parent / "orders.json"
    return json.loads(data_path.read_text(encoding="utf-8"))["orders"]


def run_deterministic_workflow(user_input: str) -> None:
    print(f"{CYAN}{BOLD}[WORKFLOW INPUT]{RESET} {user_input}")
    orders = load_orders()

    # Step 1: Hardcoded rule expects an exact order ID string
    order_id = user_input.strip().upper()
    print(f"{YELLOW}[STEP 1 · FIXED RULE]{RESET} Direct dictionary lookup for key: {order_id!r}")

    if order_id not in orders:
        print(f"{RED}{BOLD}[WORKFLOW FAILED · KeyError]{RESET} No exact order ID matched.")
        print(f"{RED}[REASON]{RESET} Hardcoded workflow cannot parse natural language, search by item name, or evaluate reship policies.")
        sys.exit(1)

    order = orders[order_id]
    print(f"{GREEN}{BOLD}[STEP 2 · FIXED OUTPUT]{RESET} {order['order_id']} | {order['item']} | Status: {order['status']} | Carrier: {order['carrier']} ({order['tracking']})")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 deterministic_workflow.py '<order_id_or_request>'")
        sys.exit(1)
    run_deterministic_workflow(sys.argv[1])
