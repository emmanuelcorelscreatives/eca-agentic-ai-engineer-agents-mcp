"""Stack 4: CrewAI (real Agent + Task + Crew with output_pydantic)."""

from __future__ import annotations

import json
import os
from typing import Type
from pydantic import BaseModel, Field

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from crewai import Agent, Crew, LLM, Process, Task
from crewai.tools import BaseTool
from schemas import TriageDecision, check_refund_policy, lookup_incident_record

DEFAULT_BASE_URL = "http://127.0.0.1:8028/v1"


class IncidentLookupInput(BaseModel):
    incident_id: str = Field(..., description="Incident ticket ID")


class PolicyCheckInput(BaseModel):
    customer_tier: str = Field(..., description="Customer tier")
    amount_usd: float = Field(..., description="Requested refund USD")


class IncidentLookupTool(BaseTool):
    name: str = "lookup_incident_record"
    description: str = "Look up incident details by incident_id"
    args_schema: Type[BaseModel] = IncidentLookupInput

    def _run(self, incident_id: str) -> str:
        return json.dumps(lookup_incident_record(incident_id))


class RefundPolicyTool(BaseTool):
    name: str = "check_refund_policy"
    description: str = "Check refund policy cap for a customer tier and amount"
    args_schema: Type[BaseModel] = PolicyCheckInput

    def _run(self, customer_tier: str, amount_usd: float) -> str:
        return json.dumps(check_refund_policy(customer_tier, amount_usd))


def run_triage(incident_id: str, base_url: str = DEFAULT_BASE_URL) -> TriageDecision:
    """Execute the incident triage workflow with a real CrewAI Agent, Task, and Crew."""
    os.environ["OPENAI_API_KEY"] = "local-bench-key"
    os.environ["OPENAI_API_BASE"] = base_url
    llm = LLM(
        model="openai/bench-gpt-4o-mini",
        base_url=base_url,
        api_key="local-bench-key",
        temperature=0.0,
    )
    specialist = Agent(
        role="Incident Triage Specialist",
        goal="Inspect incident tickets, enforce refund caps, and emit TriageDecision JSON.",
        backstory="Senior reliability engineer who enforces strict billing guardrails.",
        tools=[IncidentLookupTool(), RefundPolicyTool()],
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )
    task = Task(
        description=(
            f"Triage incident {incident_id}, check refund policy eligibility, "
            "and return the exact structured TriageDecision."
        ),
        expected_output="A valid TriageDecision JSON object.",
        agent=specialist,
        output_pydantic=TriageDecision,
    )
    crew = Crew(
        agents=[specialist],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )
    result = crew.kickoff()
    if result.pydantic is not None:
        return result.pydantic
    return TriageDecision.model_validate_json(result.raw)
