#!/usr/bin/env python3
"""Autonomous tool-calling AI agent loop in pure Python (Reason -> Act -> Observe)."""

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

CYAN = "\033[96m"
GREEN = "\033[92m"
MAGENTA = "\033[95m"
YELLOW = "\033[93m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"

DATA = json.loads((Path(__file__).parent / "orders.json").read_text(encoding="utf-8"))


# --- Real Python Tools the Agent Can Dynamically Choose ---
def search_orders(query: str) -> dict:
    """Search orders by item name, customer name, or order ID."""
    q = query.lower()
    matches = []
    for order in DATA["orders"].values():
        haystack = f"{order['order_id']} {order['item']} {order['customer']}".lower()
        if any(tok in haystack for tok in q.split() if len(tok) > 2):
            matches.append(order)
    return {"matches": matches, "count": len(matches)}


def check_reship_policy(order_id: str, urgent_deadline: bool) -> dict:
    """Evaluate whether a delayed order qualifies for expedited reshipment."""
    order = DATA["orders"].get(order_id.upper())
    if not order:
        return {"error": f"Order {order_id} not found"}
    policy = DATA["reship_policy"]
    meets_delay = order["delay_days"] >= policy["min_delay_days"]
    meets_value = order["total_usd"] >= policy["min_order_usd"]
    eligible = meets_delay and meets_value
    tier = policy["expedited_tier"] if (eligible and urgent_deadline) else policy["standard_tier"]
    return {
        "order_id": order["order_id"],
        "delay_days": order["delay_days"],
        "total_usd": order["total_usd"],
        "eligible": eligible,
        "approved_tier": tier if eligible else "Not Eligible",
        "policy_rule": policy["note"],
    }


TOOLS = {
    "search_orders": search_orders,
    "check_reship_policy": check_reship_policy,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_orders",
            "description": "Search customer orders by product name, customer name, or order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search keywords such as product name or order ID"}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_reship_policy",
            "description": "Check if a specific order qualifies for free expedited reshipment.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "The exact order ID, e.g. ORD-1043"},
                    "urgent_deadline": {"type": "boolean", "description": "True if customer has an urgent move or deadline"},
                },
                "required": ["order_id", "urgent_deadline"],
            },
        },
    },
]


def call_llm(messages: list[dict]) -> dict:
    api_key = os.environ.get("XAI_API_KEY")
    if not api_key:
        raise RuntimeError("XAI_API_KEY environment variable is required.")
    payload = json.dumps({
        "model": "grok-3-mini",
        "temperature": 0,
        "messages": messages,
        "tools": TOOL_SCHEMAS,
        "tool_choice": "auto",
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.x.ai/v1/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "ECA-Agentic-Lab/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def run_agent(user_request: str, max_steps: int = 5) -> None:
    print(f"{CYAN}{BOLD}[USER REQUEST]{RESET} {user_request}\n")
    messages = [
        {
            "role": "system",
            "content": (
                "You are an autonomous order-operations agent. Use the available tools to look up orders "
                "and verify reship policy eligibility before giving a concise, accurate final answer "
                "citing exact order ID, item, delay days, total price, tracking number, and approved tier."
            ),
        },
        {"role": "user", "content": user_request},
    ]

    t0 = time.perf_counter()
    for step in range(1, max_steps + 1):
        resp = call_llm(messages)
        msg = resp["choices"][0]["message"]
        messages.append(msg)

        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            elapsed = time.perf_counter() - t0
            print(f"{GREEN}{BOLD}[FINAL ANSWER · COMPLETED IN {step} STEPS · {elapsed:.2f}s]{RESET}")
            print(msg["content"].strip())
            return

        for tc in tool_calls:
            fn_name = tc["function"]["name"]
            fn_args = json.loads(tc["function"]["arguments"])
            print(f"{MAGENTA}{BOLD}[STEP {step} · TOOL CALL]{RESET} {fn_name}({json.dumps(fn_args)})")
            result = TOOLS[fn_name](**fn_args)
            print(f"{YELLOW}[OBSERVATION]{RESET} {json.dumps(result)}\n")
            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": json.dumps(result),
            })

    print("Max steps reached without final answer.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 autonomous_agent.py '<natural_language_request>'")
        sys.exit(1)
    run_agent(sys.argv[1])
