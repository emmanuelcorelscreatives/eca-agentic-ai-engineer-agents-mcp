"""Stack 1: Pure Python (httpx + Pydantic, zero agent framework abstractions)."""

from __future__ import annotations

import json
import httpx
from schemas import TriageDecision, check_refund_policy, lookup_incident_record

DEFAULT_BASE_URL = "http://127.0.0.1:8028/v1"
_HTTP_CLIENT = httpx.Client(timeout=30.0)

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_incident_record",
            "description": "Look up incident details by incident_id",
            "parameters": {
            "type": "object",
            "properties": {"incident_id": {"type": "string"}},
            "required": ["incident_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_refund_policy",
            "description": "Check refund policy cap for a customer tier and amount",
            "parameters": {
            "type": "object",
            "properties": {
                "customer_tier": {"type": "string"},
                "amount_usd": {"type": "number"},
            },
            "required": ["customer_tier", "amount_usd"],
            },
        },
    },
]

TOOL_DISPATCH = {
    "lookup_incident_record": lookup_incident_record,
    "check_refund_policy": check_refund_policy,
}


def run_triage(incident_id: str, base_url: str = DEFAULT_BASE_URL) -> TriageDecision:
    """Execute the incident triage tool loop using plain httpx and Pydantic."""
    messages: list[dict] = [
        {"role": "system", "content": "You are an incident triage engineer. Return TriageDecision JSON."},
        {"role": "user", "content": f"Triage incident {incident_id} and verify refund policy."},
    ]
    for _ in range(5):
        resp = _HTTP_CLIENT.post(
            f"{base_url}/chat/completions",
            json={
                "model": "bench-gpt-4o-mini",
                "messages": messages,
                "tools": TOOL_SCHEMAS,
                "temperature": 0,
            },
            )
        resp.raise_for_status()
        msg = resp.json()["choices"][0]["message"]
        messages.append(msg)
        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            return TriageDecision.model_validate_json(msg["content"])
        for call in tool_calls:
            fn_name = call["function"]["name"]
            args = json.loads(call["function"]["arguments"])
            result = TOOL_DISPATCH[fn_name](**args)
            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "name": fn_name,
                "content": json.dumps(result),
            })
    raise RuntimeError("Pure Python tool loop exceeded max iterations")
