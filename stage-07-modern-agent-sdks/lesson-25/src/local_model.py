"""Deterministic offline Model subclass for the OpenAI Agents SDK ($0 API spend).

Students can run the 100% real openai-agents Runner, handoffs, guardrails,
SQLiteSession, and MCPServerStdio locally, or set USE_LIVE_OPENAI=1 with
OPENAI_API_KEY to switch to live OpenAI models.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from agents import Model, ModelResponse, ModelSettings, Usage
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)


def _extract_messages_and_outputs(items: str | list[Any]) -> tuple[list[str], dict[str, dict]]:
    user_msgs: list[str] = []
    tool_outputs: dict[str, dict] = {}
    call_id_to_name: dict[str, str] = {}

    if isinstance(items, str):
        return [items], {}

    for item in items:
        if not isinstance(item, dict):
            continue
        itype = item.get("type")
        role = item.get("role")
        if role == "user":
            content = item.get("content", "")
            if isinstance(content, str):
                user_msgs.append(content)
            elif isinstance(content, list):
                text = " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("text"))
                if text:
                    user_msgs.append(text)
        elif itype == "function_call":
            call_id_to_name[str(item.get("call_id", ""))] = str(item.get("name", ""))
        elif itype == "function_call_output":
            cid = str(item.get("call_id", ""))
            name = call_id_to_name.get(cid, cid)
            raw = item.get("output", "")
            parsed = _parse_mcp_payload(raw)
            tool_outputs[name] = parsed
    return user_msgs, tool_outputs


def _parse_mcp_payload(raw: Any) -> dict:
    if isinstance(raw, dict):
        if "text" in raw and isinstance(raw["text"], str):
            try:
                return json.loads(raw["text"])
            except Exception:
                return raw
        return raw
    if isinstance(raw, list) and raw:
        return _parse_mcp_payload(raw[0])
    text = str(raw).strip()
    try:
        outer = json.loads(text)
        return _parse_mcp_payload(outer)
    except Exception:
        return {"raw": text}

def _text_msg(text: str, msg_id: str) -> ModelResponse:
    return ModelResponse(
        output=[
            ResponseOutputMessage(
                id=msg_id,
                type="message",
                role="assistant",
                status="completed",
                content=[ResponseOutputText(type="output_text", text=text, annotations=[])],
            )
        ],
        usage=Usage(requests=1, input_tokens=96, output_tokens=48, total_tokens=144),
        response_id=f"resp_{msg_id}",
    )


def _tool_call(name: str, args: dict, call_id: str) -> ModelResponse:
    return ModelResponse(
        output=[
            ResponseFunctionToolCall(
                id=f"fc_{call_id}",
                call_id=call_id,
                type="function_call",
                name=name,
                arguments=json.dumps(args),
                status="completed",
            )
        ],
        usage=Usage(requests=1, input_tokens=84, output_tokens=32, total_tokens=116),
        response_id=f"resp_{call_id}",
    )


class CloudDeskModel(Model):
    """Deterministic OpenAI Agents SDK Model driving Triage, Billing MCP, and Tech Support."""

    async def get_response(
        self,
        system_instructions: str | None,
        input: str | list[Any],
        model_settings: ModelSettings,
        tools: list[Any],
        output_schema: Any,
        handoffs: list[Any],
        tracing: Any,
        *,
        previous_response_id: str | None = None,
        conversation_id: str | None = None,
        prompt: Any = None,
    ) -> ModelResponse:
        sys_txt = (system_instructions or "").lower()
        user_msgs, tool_outputs = _extract_messages_and_outputs(input)
        full_history = " ".join(user_msgs)
        latest = user_msgs[-1] if user_msgs else ""
        latest_low = latest.lower()

        # Find customer_id and invoice_id anywhere in SQLiteSession history
        cust_match = re.search(r"CUST-\d+", full_history, re.IGNORECASE)
        inv_match = re.search(r"INV-\d{4}-\d+", full_history, re.IGNORECASE)
        cust_id = cust_match.group(0).upper() if cust_match else "CUST-8042"
        inv_id = inv_match.group(0).upper() if inv_match else "INV-2026-991"

        # 1. TriageAgent: route via real SDK handoff tool calls
        if "triage" in sys_txt and handoffs:
            handoff_names = [h.tool_name for h in handoffs]
            if any(k in latest_low for k in ("latency", "502", "timeout", "outage", "api", "cluster")):
                target = next((n for n in handoff_names if "tech" in n.lower()), handoff_names[-1])
                return _tool_call(target, {}, "handoff_tech_01")
            target = next((n for n in handoff_names if "billing" in n.lower()), handoff_names[0])
            return _tool_call(target, {}, "handoff_billing_01")

        # 2. Simulated secret-leak test (caught by @output_guardrail!)
        if "simulate_secret_leak" in latest_low:
            return _text_msg(
                "Billing debug token attached: sk-internal-billing-9941 for account " + cust_id,
                "msg_leak_01",
            )

        # 3. BillingSpecialist: invoke real MCPServerStdio tools step-by-step
        if "billing" in sys_txt:
            tool_names = {getattr(t, "name", "") for t in tools}
            if "get_customer_account" in tool_names and "get_customer_account" not in tool_outputs:
                return _tool_call("get_customer_account", {"customer_id": cust_id}, "mcp_acct_01")
            if "list_recent_invoices" in tool_names and "list_recent_invoices" not in tool_outputs:
                return _tool_call("list_recent_invoices", {"customer_id": cust_id}, "mcp_inv_02")

            # Follow-up turn asking about refund eligibility (using SQLiteSession context!)
            if any(k in latest_low for k in ("refund", "eligible", "credit", "policy")):
                if "calculate_refund_eligibility" in tool_names and "calculate_refund_eligibility" not in tool_outputs:
                    return _tool_call(
                        "calculate_refund_eligibility",
                        {"invoice_id": inv_id, "reason": "Duplicate GPU cluster autoscaling charge"},
                        "mcp_refund_03",
                    )
                elig = tool_outputs.get("calculate_refund_eligibility", {})
                return _text_msg(
                    f"Using your saved session context for {cust_id} ({inv_id}): "
                    f"Refund eligibility is APPROVED under policy {elig.get('policy_code', 'POL-30DAY-SLA')}. "
                    f"Refund amount: ${elig.get('refund_amount_usd', 420.0):.2f} USD "
                    f"(charged {elig.get('days_since_charge', 6)} days ago, within the 30-day SLA window).",
                    "msg_billing_refund",
                )

            acct = tool_outputs.get("get_customer_account", {}).get("account", {})
            invs = tool_outputs.get("list_recent_invoices", {}).get("invoices", [])
            top_inv = invs[0] if invs else {"invoice_id": inv_id, "amount_usd": 420.0, "days_since_charge": 6}
            return _text_msg(
                f"BillingSpecialist checked {acct.get('company', 'Northwind Cloud Labs')} ({cust_id}, "
                f"plan: {acct.get('plan', 'Enterprise GPU Pro')}). Found {len(invs)} recent invoices; "
                f"latest is {top_inv['invoice_id']} for ${top_inv['amount_usd']:.2f} USD "
                f"({top_inv['days_since_charge']} days ago: {top_inv.get('item', 'duplicate charge')}). "
                f"Ask if you want me to verify automated SLA refund eligibility.",
                "msg_billing_summary",
            )

        # 4. TechSupportSpecialist
        return _text_msg(
            f"TechSupportSpecialist reviewed cluster telemetry for {cust_id}: "
            f"No active control-plane outage detected. Recommended action: inspect autoscaler cooldown "
            f"thresholds and retry with exponential backoff.",
            "msg_tech_01",
        )

    def stream_response(self, *args: Any, **kwargs: Any):  # pragma: no cover
        raise NotImplementedError("Use Runner.run for deterministic lab execution.")


def resolve_model() -> Model | str:
    """Use CloudDeskModel offline by default, or live OpenAI when USE_LIVE_OPENAI=1."""
    if os.getenv("USE_LIVE_OPENAI") == "1" and os.getenv("OPENAI_API_KEY"):
        return os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    return CloudDeskModel()
