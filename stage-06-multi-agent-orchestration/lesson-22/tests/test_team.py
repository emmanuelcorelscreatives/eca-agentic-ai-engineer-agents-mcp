"""Unit & Integration Tests for the Framework-Free 4-Agent Team."""

from __future__ import annotations

import pytest

from src.protocol import BudgetExceededError, TeamBlackboard
from src.team_orchestrator import TeamOrchestrator


def test_planner_produces_typed_dependency_graph():
    orch = TeamOrchestrator(max_revisions=3)
    report = orch.run_mission(scenario_id="pg_failover")
    tasks = report.blackboard.tasks
    assert [t.task_id for t in tasks] == ["T1", "T2", "T3"]
    assert tasks[1].depends_on == ["T1"]
    assert tasks[2].depends_on == ["T2"]


def test_researcher_populates_cited_evidence_cards():
    orch = TeamOrchestrator(max_revisions=3)
    report = orch.run_mission(scenario_id="pg_failover")
    card_ids = [c.card_id for c in report.blackboard.evidence_cards]
    assert card_ids == ["EV-01", "EV-02", "EV-03", "EV-04", "EV-05"]
    ev_map = {c.card_id: c.value for c in report.blackboard.evidence_cards}
    assert ev_map["EV-03"] == "2500"


def test_blackboard_message_bus_and_correlation_ids():
    orch = TeamOrchestrator(max_revisions=3)
    report = orch.run_mission(scenario_id="pg_failover", correlation_id="CORR-TEST-99")
    msgs = report.blackboard.messages
    assert len(msgs) == 6
    assert all(m.correlation_id == "CORR-TEST-99" for m in msgs)
    assert [m.sender for m in msgs] == [
        "planner",
        "researcher",
        "executor",
        "reviewer",
        "executor",
        "reviewer",
    ]


def test_reviewer_rejects_revision_1_with_structured_fixes():
    orch = TeamOrchestrator(max_revisions=3)
    report = orch.run_mission(scenario_id="pg_failover")
    rev1_verdict = report.blackboard.verdicts[0]
    assert rev1_verdict.decision == "REJECTED"
    assert rev1_verdict.score == 0.60
    assert len(rev1_verdict.required_fixes) == 2
    assert any("2500 ms" in fix for fix in rev1_verdict.required_fixes)
    assert any("rollback_trigger" in fix for fix in rev1_verdict.required_fixes)


def test_executor_self_repairs_and_achieves_revision_2_approval():
    orch = TeamOrchestrator(max_revisions=3)
    report = orch.run_mission(scenario_id="pg_failover")
    assert report.final_status == "APPROVED"
    assert report.revisions_run == 2
    assert report.final_score == 1.00
    rev2_draft = report.blackboard.drafts[1]
    assert rev2_draft.health_check_timeout_ms == 2500
    assert "standby-b" in rev2_draft.rollback_trigger


def test_strict_revision_cap_halts_safely_with_budget_exceeded():
    orch = TeamOrchestrator(max_revisions=1)
    report = orch.run_mission(scenario_id="pg_failover")
    assert report.final_status == "BUDGET_EXCEEDED"
    assert report.revisions_run == 1
    assert report.total_messages == 5
    assert report.blackboard.messages[-1].message_type == "budget_alert"


def test_step_budget_guardrail_raises_on_overflow():
    board = TeamBlackboard(
        correlation_id="CORR-CAP",
        scenario_id="pg_failover",
        goal="Guardrail check",
        max_total_steps=1,
    )
    board.post_message("planner", "researcher", "task_plan", "step 1", 50, 5.0)
    with pytest.raises(BudgetExceededError):
        board.post_message("researcher", "executor", "evidence_bundle", "step 2", 50, 5.0)


def test_payments_rate_limit_scenario_end_to_end():
    orch = TeamOrchestrator(max_revisions=3)
    report = orch.run_mission(scenario_id="payments_rate_limit")
    assert report.final_status == "APPROVED"
    assert report.revisions_run == 2
    assert report.final_score == 1.00
    assert report.blackboard.drafts[1].health_check_timeout_ms == 120
