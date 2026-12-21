"""Lesson 6: Complete ReAct Agent in Pure Python (No Frameworks)
Emmanuel Corels Academy — Agentic AI Engineer Course
"""

import json
import os
import time
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL = "grok-4.20-0309-non-reasoning"
MAX_STEPS = 6
TRACE_PATH = Path(__file__).parent / "react_trace.json"

# 1. Tiny local order database (easy to follow, 100% deterministic)
ORDERS_DB = {
    "ORD-4821": {
        "order_id": "ORD-4821",
        "customer": "Maya Lin",
        "item": "Mechanical Keyboard Pro",
        "amount_usd": 149.00,
        "days_since_purchase": 12,
        "status": "delivered",
    },
    "ORD-3104": {
        "order_id": "ORD-3104",
        "customer": "Maya Lin",
        "item": "USB-C Multiport Dock",
        "amount_usd": 79.00,
        "days_since_purchase": 45,
        "status": "delivered",
    },
}


# 2. Three clean local Python tools
def search_orders_by_customer(customer_name: str) -> dict:
    matches = [
        {"order_id": o["order_id"], "item": o["item"], "days_since_purchase": o["days_since_purchase"]}
        for o in ORDERS_DB.values()
        if o["customer"].lower() == customer_name.strip().lower()
    ]
    if not matches:
        return {"error": f"No orders found for customer '{customer_name}'."}
    return {"customer": customer_name, "orders": matches}


def get_order_details(order_id: str) -> dict:
    order = ORDERS_DB.get(order_id.strip().upper())
    if not order:
        return {
            "error": f"Order '{order_id}' not found.",
            "hint": "Call search_orders_by_customer to find valid ORD-XXXX order IDs.",
        }
    return order


def calculate_refund(order_id: str, days_since_purchase: int) -> dict:
    order = ORDERS_DB.get(order_id.strip().upper())
    if not order:
        return {"error": f"Cannot calculate refund: order '{order_id}' not found."}
    amount = order["amount_usd"]
    if days_since_purchase <= 14:
        return {
            "order_id": order["order_id"],
            "eligible": True,
            "policy_tier": "14-Day Full Refund",
            "refund_percent": 100,
            "restocking_fee_usd": 0.00,
            "refund_amount_usd": round(amount, 2),
        }
    if days_since_purchase <= 30:
        fee = round(amount * 0.15, 2)
        return {
            "order_id": order["order_id"],
            "eligible": True,
            "policy_tier": "30-Day Standard Refund (15% restocking fee)",
            "refund_percent": 85,
            "restocking_fee_usd": fee,
            "refund_amount_usd": round(amount - fee, 2),
        }
    return {
        "order_id": order["order_id"],
        "eligible": False,
        "policy_tier": "Outside 30-Day Return Window",
        "refund_percent": 0,
        "restocking_fee_usd": 0.00,
        "refund_amount_usd": 0.00,
    }


TOOL_REGISTRY = {
    "search_orders_by_customer": search_orders_by_customer,
    "get_order_details": get_order_details,
    "calculate_refund": calculate_refund,
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_orders_by_customer",
            "description": "Find all order IDs and item names belonging to a customer.",
            "parameters": {
                "type": "object",
                "properties": {"customer_name": {"type": "string"}},
                "required": ["customer_name"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order_details",
            "description": "Fetch full details for a single order ID such as ORD-4821.",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_refund",
            "description": "Calculate policy-checked refund eligibility and exact dollar amount.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "days_since_purchase": {"type": "integer"},
                },
                "required": ["order_id", "days_since_purchase"],
                "additionalProperties": False,
            },
        },
    },
]

DEFAULT_PROMPT = (
    "Hi, I'm Maya Lin. I think my keyboard order was ORD-999 — "
    "can you check that order and tell me the exact refund amount I'm eligible for?"
)


def run_react_agent(user_prompt: str = DEFAULT_PROMPT, verbose: bool = True) -> dict:
    client = OpenAI(api_key=os.environ["XAI_API_KEY"], base_url="https://api.x.ai/v1")
    messages = [
        {
            "role": "system",
            "content": (
                "You are a precise e-commerce support agent using a ReAct workflow. "
                "Always verify order details and refund amounts using your tools. "
                "If a tool returns an error with a hint, read it and self-correct on the next step."
            ),
        },
        {"role": "user", "content": user_prompt},
    ]

    steps = []
    total_tokens = 0
    self_corrections = 0
    prev_had_error = False
    t_start = time.perf_counter()

    if verbose:
        print("=== Pure Python ReAct Agent (MAX_STEPS = 6) ===")
        print(f"Model : {MODEL}")
        print(f"Prompt: {user_prompt}\n")

    step = 0
    final_answer = None

    while step < MAX_STEPS:
        step += 1
        t0 = time.perf_counter()
        resp = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000)
        msg = resp.choices[0].message
        finish_reason = resp.choices[0].finish_reason
        usage_tokens = resp.usage.total_tokens if resp.usage else 0
        total_tokens += usage_tokens

        messages.append(msg.model_dump(exclude_none=True))

        # Stop condition: model returned final grounded answer
        if finish_reason == "stop" or not msg.tool_calls:
            final_answer = msg.content or ""
            step_record = {
                "step": step,
                "phase": "FINAL_ANSWER",
                "finish_reason": finish_reason,
                "latency_ms": latency_ms,
                "tokens": usage_tokens,
                "tool_calls": [],
                "final_answer": final_answer,
            }
            steps.append(step_record)
            if verbose:
                print(f"[STEP {step}/{MAX_STEPS}] FINAL ANSWER ({latency_ms} ms | {usage_tokens} tokens)")
                print(f"{final_answer}\n")
            break

        # Tool-calling turn: ACT -> OBSERVE (and detect SELF-CORRECTION)
        is_recovery = prev_had_error
        if is_recovery:
            self_corrections += 1

        step_calls = []
        current_had_error = False
        for tc in msg.tool_calls:
            fn_name = tc.function.name
            args = json.loads(tc.function.arguments or "{}")
            fn = TOOL_REGISTRY.get(fn_name)
            result = fn(**args) if fn else {"error": f"Unknown tool '{fn_name}'"}
            is_err = "error" in result
            if is_err:
                current_had_error = True

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result),
            })
            step_calls.append({
                "id": tc.id,
                "name": fn_name,
                "arguments": args,
                "observation": result,
                "is_error": is_err,
            })

            if verbose:
                tag = "SELF-CORRECT" if is_recovery else "ACT"
                print(f"[STEP {step}/{MAX_STEPS}] {tag} -> {fn_name}({json.dumps(args)})")
                obs_tag = "OBSERVE [ERROR]" if is_err else "OBSERVE [OK]"
                print(f"           {obs_tag} -> {json.dumps(result)} ({latency_ms} ms | {usage_tokens} tokens)\n")

        steps.append({
            "step": step,
            "phase": "SELF_CORRECT" if is_recovery else "ACT_OBSERVE",
            "finish_reason": finish_reason,
            "latency_ms": latency_ms,
            "tokens": usage_tokens,
            "tool_calls": step_calls,
            "had_error": current_had_error,
        })
        prev_had_error = current_had_error

    total_ms = round((time.perf_counter() - t_start) * 1000)
    status = "COMPLETED" if final_answer is not None else "MAX_STEPS_REACHED"

    trace = {
        "model": MODEL,
        "max_steps": MAX_STEPS,
        "prompt": user_prompt,
        "status": status,
        "steps_used": len(steps),
        "self_corrections": self_corrections,
        "total_tokens": total_tokens,
        "total_latency_ms": total_ms,
        "final_answer": final_answer or "Stopped safely at MAX_STEPS.",
        "steps": steps,
    }
    TRACE_PATH.write_text(json.dumps(trace, indent=2))

    if verbose:
        print("=== ReAct Loop Summary ===")
        print(f"Status          : {status}")
        print(f"Steps Used      : {len(steps)} / {MAX_STEPS}")
        print(f"Self-Corrections: {self_corrections}")
        print(f"Total Tokens    : {total_tokens}")
        print(f"Total Latency   : {total_ms} ms")
        print(f"Trace Saved     : {TRACE_PATH.name}")
    return trace


if __name__ == "__main__":
    run_react_agent()
