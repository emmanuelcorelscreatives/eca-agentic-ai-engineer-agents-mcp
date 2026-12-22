"""Bounded Multi-Agent Team Orchestrator: Planner -> Researcher -> Executor <-> Reviewer."""

from __future__ import annotations

from pydantic import BaseModel

from src.agents import ExecutorAgent, PlannerAgent, ResearcherAgent, ReviewerAgent
from src.protocol import TeamBlackboard

SCENARIO_GOALS = {
    "pg_failover": "PostgreSQL Read-Replica Failover Runbook for Checkout API",
    "payments_rate_limit": "API Gateway Rate-Limit Rollout for Payments v3",
}


class MissionReport(BaseModel):
    correlation_id: str
    scenario_id: str
    goal: str
    final_status: str
    revisions_run: int
    total_messages: int
    total_tokens: int
    total_latency_ms: float
    final_score: float
    blackboard: TeamBlackboard


class TeamOrchestrator:
    """Coordinates the 4-agent team with strict revision and step budgets."""

    def __init__(self, max_revisions: int = 3, max_total_steps: int = 12) -> None:
        self.max_revisions = max_revisions
        self.max_total_steps = max_total_steps
        self.planner = PlannerAgent()
        self.researcher = ResearcherAgent()
        self.executor = ExecutorAgent()
        self.reviewer = ReviewerAgent()

    def run_mission(
        self,
        scenario_id: str = "pg_failover",
        goal: str | None = None,
        correlation_id: str = "CORR-2201",
    ) -> MissionReport:
        resolved_goal = goal or SCENARIO_GOALS.get(
            scenario_id, SCENARIO_GOALS["pg_failover"]
        )
        board = TeamBlackboard(
            correlation_id=correlation_id,
            scenario_id=scenario_id,
            goal=resolved_goal,
            max_revisions=self.max_revisions,
            max_total_steps=self.max_total_steps,
        )

        self.planner.run(board)
        self.researcher.run(board)

        revisions_run = 0
        for rev in range(1, self.max_revisions + 1):
            revisions_run = rev
            self.executor.run(board, revision=rev)
            verdict = self.reviewer.run(board)
            if verdict.decision == "APPROVED":
                board.status = "APPROVED"
                break
        else:
            board.status = "BUDGET_EXCEEDED"
            board.post_message(
                sender="orchestrator",
                recipient="orchestrator",
                message_type="budget_alert",
                payload_summary=(
                    f"Halted cleanly: max_revisions={self.max_revisions} reached without approval"
                ),
                token_estimate=45,
                latency_ms=2.1,
            )

        total_latency = round(sum(m.latency_ms for m in board.messages), 2)
        final_verdict = board.latest_verdict()
        return MissionReport(
            correlation_id=board.correlation_id,
            scenario_id=board.scenario_id,
            goal=board.goal,
            final_status=board.status,
            revisions_run=revisions_run,
            total_messages=len(board.messages),
            total_tokens=board.total_tokens(),
            total_latency_ms=total_latency,
            final_score=final_verdict.score if final_verdict else 0.0,
            blackboard=board,
        )
