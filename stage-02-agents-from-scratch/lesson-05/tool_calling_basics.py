"""Lesson 5: Function & Tool Calling Under the Hood — Schemas & Dispatchers."""

import json
import os
import time
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL = os.getenv("XAI_MODEL", "grok-4.20-0309-non-reasoning")
BASE_URL = os.getenv("XAI_BASE_URL", "https://api.x.ai/v1")
TRACE_PATH = Path(__file__).parent / "last_trace.json"

# 1. Plain local Python functions (the LLM never executes these directly)
SERVICE_CATALOG = {
    "payments-api": {"status": "healthy", "latency_ms": 42, "uptime_pct": 99.98, "region": "us-east-1"},
    "auth-service": {"status": "degraded", "latency_ms": 318, "uptime_pct": 98.40, "region": "eu-west-1"},
    "search-index": {"status": "healthy", "latency_ms": 67, "uptime_pct": 99.95, "region": "us-west-2"},
}


def get_service_health(service_name: str) -> dict:
    """Return live health metrics for a named backend service."""
    key = service_name.strip().lower()
    if key not in SERVICE_CATALOG:
        return {"service": key, "status": "unknown", "error": f"Service '{key}' not found"}
    return {"service": key, **SERVICE_CATALOG[key]}


def estimate_monthly_cost(requests_per_day: int, avg_tokens: int) -> dict:
    """Estimate monthly LLM spend at $2.00 per 1,000,000 blended tokens."""
    monthly_requests = int(requests_per_day) * 30
    monthly_tokens = monthly_requests * int(avg_tokens)
    estimated_usd = round((monthly_tokens / 1_000_000) * 2.00, 2)
    return {
        "requests_per_day": int(requests_per_day),
        "avg_tokens": int(avg_tokens),
        "monthly_requests": monthly_requests,
        "monthly_tokens": monthly_tokens,
        "rate_per_1m_usd": 2.00,
        "estimated_usd": estimated_usd,
    }


# 2. Explicit allowlist dispatcher (NEVER use eval() on LLM output)
TOOL_REGISTRY = {
    "get_service_health": get_service_health,
    "estimate_monthly_cost": estimate_monthly_cost,
}

# 3. JSON Schema definitions sent to the LLM so it knows how to request tools
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_service_health",
            "description": "Look up current health status, latency, uptime, and region for a backend service.",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Backend service name, e.g. payments-api, auth-service, or search-index.",
                    }
                },
                "required": ["service_name"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "estimate_monthly_cost",
            "description": "Calculate 30-day monthly token volume and estimated USD cost at $2.00 per 1M tokens.",
            "parameters": {
                "type": "object",
                "properties": {
                    "requests_per_day": {"type": "integer", "description": "Average API requests per day."},
                    "avg_tokens": {"type": "integer", "description": "Average total tokens per request."},
                },
                "required": ["requests_per_day", "avg_tokens"],
                "additionalProperties": False,
            },
        },
    },
]


def execute_tool(name: str, raw_arguments: str) -> dict:
    """Safely validate and dispatch a tool call via TOOL_REGISTRY."""
    fn = TOOL_REGISTRY.get(name)
    if fn is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        args = json.loads(raw_arguments)
        return fn(**args)
    except Exception as exc:
        return {"error": f"Tool execution failed: {exc}"}


def run_tool_handshake(user_prompt: str) -> dict:
    """Execute the full 4-step tool-calling handshake and return the trace."""
    client = OpenAI(api_key=os.environ["XAI_API_KEY"], base_url=BASE_URL)
    messages = [
        {
            "role": "system",
            "content": (
                "You are a concise cloud operations assistant. Use the provided tools for live "
                "service health and monthly cost math. Report exact numbers returned by the tools."
            ),
        },
        {"role": "user", "content": user_prompt},
    ]

    # STEP 1: Send user prompt + TOOLS schema list to the LLM
    t1 = time.perf_counter()
    first_resp = client.chat.completions.create(
        model=MODEL, messages=messages, tools=TOOLS, tool_choice="auto", temperature=0
    )
    step1_ms = round((time.perf_counter() - t1) * 1000)
    choice1 = first_resp.choices[0]
    assistant_msg = choice1.message

    # STEP 2: Inspect the model's structured tool_calls JSON request
    tool_calls_data = []
    if assistant_msg.tool_calls:
        messages.append(assistant_msg.model_dump(exclude_none=True))
        for tc in assistant_msg.tool_calls:
            tool_calls_data.append({
                "id": tc.id,
                "name": tc.function.name,
                "arguments": tc.function.arguments,
            })

    # STEP 3: Python TOOL_REGISTRY dispatcher executes real functions & appends role="tool"
    dispatch_results = []
    for tc in tool_calls_data:
        result = execute_tool(tc["name"], tc["arguments"])
        tool_msg = {
            "role": "tool",
            "tool_call_id": tc["id"],
            "content": json.dumps(result),
        }
        messages.append(tool_msg)
        dispatch_results.append({
            "tool_call_id": tc["id"],
            "name": tc["name"],
            "arguments": json.loads(tc["arguments"]),
            "result": result,
            "tool_message": tool_msg,
        })

    # STEP 4: Send updated messages back to the LLM for the grounded final answer
    t2 = time.perf_counter()
    final_resp = client.chat.completions.create(
        model=MODEL, messages=messages, tools=TOOLS, temperature=0
    )
    step4_ms = round((time.perf_counter() - t2) * 1000)
    final_text = final_resp.choices[0].message.content or ""

    trace = {
        "model": MODEL,
        "user_prompt": user_prompt,
        "step1_request": {
            "tools_sent": [t["function"]["name"] for t in TOOLS],
            "latency_ms": step1_ms,
            "prompt_tokens": first_resp.usage.prompt_tokens,
            "completion_tokens": first_resp.usage.completion_tokens,
        },
        "step2_model_decision": {
            "finish_reason": choice1.finish_reason,
            "tool_calls": tool_calls_data,
        },
        "step3_dispatcher": dispatch_results,
        "step4_final_response": {
            "finish_reason": final_resp.choices[0].finish_reason,
            "latency_ms": step4_ms,
            "prompt_tokens": final_resp.usage.prompt_tokens,
            "completion_tokens": final_resp.usage.completion_tokens,
            "total_tokens_both_calls": first_resp.usage.total_tokens + final_resp.usage.total_tokens,
            "content": final_text,
        },
    }
    TRACE_PATH.write_text(json.dumps(trace, indent=2))
    return trace


if __name__ == "__main__":
    prompt = (
        "Check the health of payments-api and estimate our monthly cost for "
        "12000 requests per day at 850 average tokens."
    )
    print("\n=== STEP 1: Sending User Prompt + 2 Tool Schemas ===")
    print(f"Prompt : {prompt}")
    trace = run_tool_handshake(prompt)

    print(f"\n=== STEP 2: Model Returned finish_reason='{trace['step2_model_decision']['finish_reason']}' ===")
    for tc in trace["step2_model_decision"]["tool_calls"]:
        print(f"  -> id={tc['id']} | function={tc['name']} | args={tc['arguments']}")

    print("\n=== STEP 3: Python TOOL_REGISTRY Executed Real Functions ===")
    for item in trace["step3_dispatcher"]:
        print(f"  -> [{item['tool_call_id']}] {item['name']}() => {json.dumps(item['result'])}")

    print("\n=== STEP 4: Grounded Final Answer From LLM ===")
    print(trace["step4_final_response"]["content"])
    print(
        f"\n[Metrics] Step 1: {trace['step1_request']['latency_ms']} ms | "
        f"Step 4: {trace['step4_final_response']['latency_ms']} ms | "
        f"Total Tokens: {trace['step4_final_response']['total_tokens_both_calls']}"
    )
    print(f"[Saved] Trace written to {TRACE_PATH.name}\n")
