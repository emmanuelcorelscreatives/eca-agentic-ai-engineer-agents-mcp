"""Stack 3: OpenAI Agents SDK (real Agent + Runner + Guardrail + function_tool)."""

from __future__ import annotations

import asyncio
import json
from openai import AsyncOpenAI
from agents import (
    Agent,
    GuardrailFunctionOutput,
    OpenAIChatCompletionsModel,
    RunConfig,
    Runner,
    function_tool,
    input_guardrail,
    set_tracing_disabled,
)
from schemas import TriageDecision, check_refund_policy, lookup_incident_record

DEFAULT_BASE_URL = "http://127.0.0.1:8028/v1"
set_tracing_disabled(True)


@function_tool
def tool_lookup_incident(incident_id: str) -> str:
    """Look up an incident ticket from the local store."""
    return json.dumps(lookup_incident_record(incident_id))


@function_tool
def tool_check_policy(customer_tier: str, amount_usd: float) -> str:
    """Check whether a requested refund passes the customer tier cap."""
    return json.dumps(check_refund_policy(customer_tier, amount_usd))


@input_guardrail
async def validate_incident_id_guardrail(ctx, agent, input_data) -> GuardrailFunctionOutput:
    """Ensure the prompt references a valid INC- ticket prefix before running."""
    text = str(input_data)
    blocked = "INC-" not in text.upper()
    return GuardrailFunctionOutput(
        output_info={"checked_input": text, "valid_ticket": not blocked},
        tripwire_triggered=blocked,
    )


async def _run_async(incident_id: str, base_url: str) -> TriageDecision:
    client = AsyncOpenAI(base_url=base_url, api_key="local-bench-key")
    model = OpenAIChatCompletionsModel(model="bench-gpt-4o-mini", openai_client=client)
    triage_agent = Agent(
        name="IncidentTriageAgent",
        instructions="Look up the incident, verify refund policy, and return TriageDecision.",
        model=model,
        tools=[tool_lookup_incident, tool_check_policy],
        input_guardrails=[validate_incident_id_guardrail],
        output_type=TriageDecision,
    )
    try:
        result = await Runner.run(
            triage_agent,
            input=f"Triage incident {incident_id} and verify refund policy.",
            run_config=RunConfig(tracing_disabled=True),
        )
        return result.final_output
    finally:
        await client.close()


def run_triage(incident_id: str, base_url: str = DEFAULT_BASE_URL) -> TriageDecision:
    """Execute the incident triage workflow with the real OpenAI Agents SDK."""
    return asyncio.run(_run_async(incident_id, base_url))
