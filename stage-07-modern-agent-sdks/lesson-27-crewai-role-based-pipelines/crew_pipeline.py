"""Role-Based Multi-Agent Collaboration with CrewAI & Structured Task Pipelines.

Demonstrates:
  1. Role-based Agents (role, goal, backstory) + custom BaseTool implementations
  2. Structured Task pipelines with context=[...] chaining & output_pydantic schemas
  3. Process.sequential vs. Process.hierarchical (with manager_llm delegation)
"""

from __future__ import annotations

import json
import os
import time
from typing import Any, Type

from crewai import Agent, Crew, LLM, Process, Task
from crewai.tools import BaseTool
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# 1. Deterministic Local Datasets (Production-Style Release Telemetry & CVEs)
# ---------------------------------------------------------------------------
TELEMETRY_DB: dict[str, dict[str, Any]] = {
    "REL-2026-042": {
        "release_id": "REL-2026-042",
        "service_name": "checkout-api",
        "error_rate_pct": 0.18,
        "p99_latency_ms": 142,
        "canary_pass_rate_pct": 99.8,
        "telemetry_status": "HEALTHY",
        "anomalies": [
            "1 transient Redis pool timeout during 5x canary load spike (auto-recovered in 120ms)"
        ],
    },
    "REL-2026-043": {
        "release_id": "REL-2026-043",
        "service_name": "payments-gateway",
        "error_rate_pct": 3.40,
        "p99_latency_ms": 890,
        "canary_pass_rate_pct": 91.2,
        "telemetry_status": "DEGRADED",
        "anomalies": [
            "PostgreSQL connection pool exhaustion under 2x traffic",
            "TLS handshake retries elevated +410% on eu-west edge nodes",
        ],
    },
}

SECURITY_DB: dict[str, dict[str, Any]] = {
    "REL-2026-042": {
        "release_id": "REL-2026-042",
        "critical_cves": 0,
        "high_cves": 1,
        "policy_passed": True,
        "risk_level": "LOW",
        "required_mitigations": [
            "Keep WAF virtual patch active for CVE-2026-1184 until next minor patch window"
        ],
    },
    "REL-2026-043": {
        "release_id": "REL-2026-043",
        "critical_cves": 2,
        "high_cves": 3,
        "policy_passed": False,
        "risk_level": "CRITICAL",
        "required_mitigations": [
            "Upgrade openssl-binding to 3.4.2 to patch CVE-2026-4401 (RCE)",
            "Rotate JWT signing key and enforce strict audience validation",
        ],
    },
}


# ---------------------------------------------------------------------------
# 2. Strictly Typed Pydantic Task Output Schemas (output_pydantic=...)
# ---------------------------------------------------------------------------
class ReleaseFindings(BaseModel):
    release_id: str = Field(..., description="Release identifier such as REL-2026-042")
    service_name: str = Field(..., description="Target microservice name")
    error_rate_pct: float = Field(..., ge=0.0, le=100.0)
    p99_latency_ms: int = Field(..., ge=0)
    telemetry_status: str = Field(..., pattern="^(HEALTHY|DEGRADED|CRITICAL)$")
    anomalies: list[str] = Field(default_factory=list)


class SecurityVerdict(BaseModel):
    release_id: str = Field(..., description="Release identifier")
    critical_cves: int = Field(..., ge=0)
    high_cves: int = Field(..., ge=0)
    policy_passed: bool
    risk_level: str = Field(..., pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    required_mitigations: list[str] = Field(default_factory=list)


class GoNoGoBrief(BaseModel):
    release_id: str = Field(..., description="Release identifier")
    decision: str = Field(..., pattern="^(GO|NO-GO)$")
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    executive_summary: str
    action_items: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 3. Custom CrewAI Tools (BaseTool with typed args_schema)
# ---------------------------------------------------------------------------
class ReleaseLookupInput(BaseModel):
    release_id: str = Field(..., description="Release ID to inspect, e.g. REL-2026-042")


class ServiceTelemetryTool(BaseTool):
    name: str = "service_telemetry_lookup"
    description: str = (
        "Fetch canary error rate, p99 latency, and anomalies for a given release_id."
    )
    args_schema: Type[BaseModel] = ReleaseLookupInput

    def _run(self, release_id: str) -> str:
        record = TELEMETRY_DB.get(release_id.strip().upper())
        if not record:
            return json.dumps({"error": f"Unknown release_id: {release_id}"})
        return json.dumps(record, indent=2)


class SecurityPolicyAuditTool(BaseTool):
    name: str = "security_policy_audit"
    description: str = (
        "Run CVE scan and compliance policy verification for a given release_id."
    )
    args_schema: Type[BaseModel] = ReleaseLookupInput

    def _run(self, release_id: str) -> str:
        record = SECURITY_DB.get(release_id.strip().upper())
        if not record:
            return json.dumps({"error": f"Unknown release_id: {release_id}"})
        return json.dumps(record, indent=2)


# ---------------------------------------------------------------------------
# 4. Build Role-Based Agents, Structured Tasks & Crew Orchestrator
# ---------------------------------------------------------------------------
def build_llm(base_url: str | None = None, model: str | None = None) -> LLM:
    resolved_base = base_url or os.environ.get("OPENAI_API_BASE", "http://127.0.0.1:8027/v1")
    resolved_key = os.environ.get("OPENAI_API_KEY", "local-demo-key")
    resolved_model = model or os.environ.get("CREW_MODEL", "openai/gpt-4o-mini")
    return LLM(
        model=resolved_model,
        base_url=resolved_base,
        api_key=resolved_key,
        temperature=0.0,
    )


def build_release_crew(
    release_id: str = "REL-2026-042",
    process_mode: str = "sequential",
    base_url: str | None = None,
    verbose: bool = False,
) -> tuple[Crew, list[Task], list[Agent]]:
    llm = build_llm(base_url=base_url)

    analyst = Agent(
        role="Release Intelligence Analyst",
        goal="Inspect canary telemetry and isolate latency or error-rate anomalies.",
        backstory=(
            "You are a principal SRE who trusts hard metrics over guesses. "
            "Always call service_telemetry_lookup before reporting findings."
        ),
        tools=[ServiceTelemetryTool()],
        llm=llm,
        allow_delegation=False,
        verbose=verbose,
    )

    security_reviewer = Agent(
        role="Security & Compliance Reviewer",
        goal="Audit CVEs and compliance gates using telemetry context from the analyst.",
        backstory=(
            "You are a Staff AppSec Engineer who blocks unsafe releases. "
            "Always call security_policy_audit and emit a strict SecurityVerdict."
        ),
        tools=[SecurityPolicyAuditTool()],
        llm=llm,
        allow_delegation=False,
        verbose=verbose,
    )

    briefing_writer = Agent(
        role="Executive Briefing Writer",
        goal="Synthesize telemetry and security verdicts into a decisive GO or NO-GO brief.",
        backstory=(
            "You write concise, board-ready release readiness decisions backed by "
            "structured evidence from upstream specialists."
        ),
        tools=[],
        llm=llm,
        allow_delegation=False,
        verbose=verbose,
    )

    telemetry_task = Task(
        description=(
            f"Analyze live canary telemetry for release {release_id}. "
            "Call service_telemetry_lookup and return a validated ReleaseFindings JSON object."
        ),
        expected_output="A ReleaseFindings Pydantic model with exact telemetry metrics.",
        agent=analyst,
        output_pydantic=ReleaseFindings,
    )

    security_task = Task(
        description=(
            f"Review security posture and policy gates for release {release_id} "
            "using the upstream telemetry findings. Call security_policy_audit "
            "and return a validated SecurityVerdict JSON object."
        ),
        expected_output="A SecurityVerdict Pydantic model with CVE counts and policy status.",
        agent=security_reviewer,
        context=[telemetry_task],
        output_pydantic=SecurityVerdict,
    )

    briefing_task = Task(
        description=(
            f"Combine the telemetry findings and security verdict for release {release_id} "
            "into a final GO or NO-GO executive briefing."
        ),
        expected_output="A GoNoGoBrief Pydantic model with decision, confidence, and action items.",
        agent=briefing_writer,
        context=[telemetry_task, security_task],
        output_pydantic=GoNoGoBrief,
    )

    tasks = [telemetry_task, security_task, briefing_task]
    agents = [analyst, security_reviewer, briefing_writer]

    if process_mode == "hierarchical":
        crew = Crew(
            agents=agents,
            tasks=tasks,
            process=Process.hierarchical,
            manager_llm=llm,
            tracing=False,
            verbose=verbose,
        )
    else:
        crew = Crew(
            agents=agents,
            tasks=tasks,
            process=Process.sequential,
            tracing=False,
            verbose=verbose,
        )

    return crew, tasks, agents


def run_release_crew(
    release_id: str = "REL-2026-042",
    process_mode: str = "sequential",
    base_url: str | None = None,
    verbose: bool = False,
) -> dict[str, Any]:
    os.environ.setdefault("OPENAI_API_KEY", "local-demo-key")
    os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
    import logging
    logging.getLogger("crewai.llms.base_llm").setLevel(logging.ERROR)
    os.environ.setdefault("OTEL_SDK_DISABLED", "true")
    os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")

    t0 = time.perf_counter()
    crew, tasks, agents = build_release_crew(
        release_id=release_id,
        process_mode=process_mode,
        base_url=base_url,
        verbose=verbose,
    )
    result = crew.kickoff(inputs={"release_id": release_id})
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    task_outputs: list[dict[str, Any]] = []
    for idx, task in enumerate(tasks, start=1):
        out = task.output
        pyd = out.pydantic.model_dump() if (out and out.pydantic) else None
        task_outputs.append(
            {
                "step": idx,
                "agent": task.agent.role if task.agent else "Manager-Delegated",
                "schema": task.output_pydantic.__name__ if task.output_pydantic else "str",
                "validated": pyd is not None,
                "pydantic": pyd,
                "raw": out.raw if out else "",
            }
        )

    final_pydantic = result.pydantic.model_dump() if result.pydantic else None
    return {
        "release_id": release_id,
        "process_mode": process_mode,
        "elapsed_ms": elapsed_ms,
        "agent_count": len(agents),
        "task_count": len(tasks),
        "final_brief": final_pydantic,
        "tasks": task_outputs,
    }
