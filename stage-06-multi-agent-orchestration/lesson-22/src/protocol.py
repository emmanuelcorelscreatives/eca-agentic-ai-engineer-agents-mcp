"""Shared Typed Message Bus & Append-Only Blackboard State for the 4-Agent Team."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

AgentRole = Literal["planner", "researcher", "executor", "reviewer", "orchestrator"]
MessageType = Literal[
    "task_plan",
    "evidence_bundle",
    "artifact_draft",
    "review_verdict",
    "budget_alert",
]


class AgentMessage(BaseModel):
    message_id: str
    correlation_id: str
    sender: AgentRole
    recipient: AgentRole
    message_type: MessageType
    payload_summary: str
    token_estimate: int = Field(ge=0)
    latency_ms: float = Field(ge=0.0)


class TaskSpec(BaseModel):
    task_id: str
    title: str
    owner: AgentRole
    depends_on: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)


class EvidenceCard(BaseModel):
    card_id: str
    source_file: str
    metric_key: str
    value: str
    constraint_note: str


class ArtifactDraft(BaseModel):
    revision: int = Field(ge=1)
    title: str
    rto_seconds: int = Field(ge=1)
    health_check_timeout_ms: int = Field(ge=1)
    rollback_trigger: str
    runbook_steps: list[str]
    config_snippet: str
    validation_checklist: list[str]
    cited_cards: list[str]


class ReviewVerdict(BaseModel):
    revision: int = Field(ge=1)
    decision: Literal["APPROVED", "REJECTED"]
    score: float = Field(ge=0.0, le=1.0)
    passed_criteria: list[str]
    failed_criteria: list[str]
    required_fixes: list[str]
    summary: str


class BudgetExceededError(RuntimeError):
    """Raised when the team exceeds its hard step guardrail."""


class TeamBlackboard(BaseModel):
    """Append-only shared workspace replacing unstructured chat-history dumping."""

    correlation_id: str
    scenario_id: str
    goal: str
    max_revisions: int = 3
    max_total_steps: int = 12
    status: Literal["RUNNING", "APPROVED", "BUDGET_EXCEEDED"] = "RUNNING"

    tasks: list[TaskSpec] = Field(default_factory=list)
    evidence_cards: list[EvidenceCard] = Field(default_factory=list)
    drafts: list[ArtifactDraft] = Field(default_factory=list)
    verdicts: list[ReviewVerdict] = Field(default_factory=list)
    messages: list[AgentMessage] = Field(default_factory=list)

    agent_tokens: dict[str, int] = Field(default_factory=dict)
    agent_steps: dict[str, int] = Field(default_factory=dict)
    total_steps: int = 0

    def post_message(
        self,
        sender: AgentRole,
        recipient: AgentRole,
        message_type: MessageType,
        payload_summary: str,
        token_estimate: int,
        latency_ms: float,
    ) -> AgentMessage:
        if self.total_steps >= self.max_total_steps:
            self.status = "BUDGET_EXCEEDED"
            raise BudgetExceededError(
                f"Step budget exhausted ({self.total_steps}/{self.max_total_steps})"
            )

        self.total_steps += 1
        self.agent_steps[sender] = self.agent_steps.get(sender, 0) + 1
        self.agent_tokens[sender] = self.agent_tokens.get(sender, 0) + token_estimate

        msg = AgentMessage(
            message_id=f"MSG-{self.total_steps:02d}",
            correlation_id=self.correlation_id,
            sender=sender,
            recipient=recipient,
            message_type=message_type,
            payload_summary=payload_summary,
            token_estimate=token_estimate,
            latency_ms=round(latency_ms, 2),
        )
        self.messages.append(msg)
        return msg

    def total_tokens(self) -> int:
        return sum(self.agent_tokens.values())

    def latest_draft(self) -> ArtifactDraft | None:
        return self.drafts[-1] if self.drafts else None

    def latest_verdict(self) -> ReviewVerdict | None:
        return self.verdicts[-1] if self.verdicts else None
