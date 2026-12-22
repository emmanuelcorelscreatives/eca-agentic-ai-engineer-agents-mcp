"""Four Specialist Agents: Planner, Researcher, Executor, and Reviewer."""

from __future__ import annotations

import json
from pathlib import Path

from src.protocol import (
    ArtifactDraft,
    EvidenceCard,
    ReviewVerdict,
    TaskSpec,
    TeamBlackboard,
)

KB_DIR = Path(__file__).resolve().parent.parent / "data" / "kb"

SCENARIO_FILES = {
    "pg_failover": KB_DIR / "pg_failover_sla.json",
    "payments_rate_limit": KB_DIR / "payments_rate_limit_kb.json",
}


class PlannerAgent:
    """Decomposes an engineering goal into ordered, typed sub-tasks with dependencies."""

    def run(self, board: TeamBlackboard) -> list[TaskSpec]:
        tasks = [
            TaskSpec(
                task_id="T1",
                title="Collect verified SLA targets and production commands",
                owner="researcher",
                depends_on=[],
                acceptance_criteria=[
                    "Cite all 5 operational evidence cards from local KB",
                ],
            ),
            TaskSpec(
                task_id="T2",
                title="Draft failover runbook, config snippet, and validation checks",
                owner="executor",
                depends_on=["T1"],
                acceptance_criteria=[
                    "RTO target matches EV-01",
                    "Pre-promotion lag or burst guard matches EV-02",
                    "Health probe timeout matches EV-03",
                    "Automated rollback trigger matches EV-04",
                    "Exact promotion command matches EV-05",
                ],
            ),
            TaskSpec(
                task_id="T3",
                title="Audit artifact against every evidence card and sign off",
                owner="reviewer",
                depends_on=["T2"],
                acceptance_criteria=[
                    "Zero missing SLA fields or stale timeouts",
                    "Score >= 0.95 required for APPROVED verdict",
                ],
            ),
        ]
        board.tasks = tasks
        board.post_message(
            sender="planner",
            recipient="researcher",
            message_type="task_plan",
            payload_summary=f"Created {len(tasks)} typed tasks (T1 -> T2 -> T3) with 5 SLA criteria",
            token_estimate=210,
            latency_ms=14.2,
        )
        return tasks


class ResearcherAgent:
    """Queries the local engineering KB and writes cited EvidenceCards to the Blackboard."""

    def run(self, board: TeamBlackboard) -> list[EvidenceCard]:
        kb_path = SCENARIO_FILES.get(board.scenario_id, SCENARIO_FILES["pg_failover"])
        raw = json.loads(kb_path.read_text(encoding="utf-8"))
        cards = [EvidenceCard(**item) for item in raw["evidence"]]
        board.evidence_cards = cards
        board.post_message(
            sender="researcher",
            recipient="executor",
            message_type="evidence_bundle",
            payload_summary=f"Verified {len(cards)} evidence cards from {kb_path.name}",
            token_estimate=320,
            latency_ms=18.6,
        )
        return cards


class ExecutorAgent:
    """Builds concrete deliverables from Blackboard evidence and repairs defects on feedback."""

    def run(self, board: TeamBlackboard, revision: int) -> ArtifactDraft:
        ev = {c.card_id: c for c in board.evidence_cards}
        rto_target = int(ev["EV-01"].value)
        verified_timeout = int(ev["EV-03"].value)
        verified_rollback = ev["EV-04"].value
        verified_cmd = ev["EV-05"].value

        if revision == 1:
            stale_timeout = 15000 if board.scenario_id == "pg_failover" else 1500
            draft = ArtifactDraft(
                revision=1,
                title=f"{board.goal} (Rev 1 Draft)",
                rto_seconds=rto_target,
                health_check_timeout_ms=stale_timeout,
                rollback_trigger="",
                runbook_steps=[
                    f"1. Confirm pre-flight guard: {ev['EV-02'].value} [EV-02]",
                    f"2. Execute promotion: {verified_cmd} [EV-05]",
                    f"3. Validate service recovery within {rto_target}s RTO [EV-01]",
                ],
                config_snippet=(
                    f"health_check_timeout_ms: {stale_timeout}\n"
                    f"rto_budget_seconds: {rto_target}\n"
                    f"rollback_trigger: null"
                ),
                validation_checklist=[
                    "Primary write probe returns HTTP 200",
                    "Replication lag check logged before cutover",
                ],
                cited_cards=["EV-01", "EV-02", "EV-05"],
            )
            summary = f"Submitted Rev 1 draft (timeout={stale_timeout}ms, rollback=MISSING)"
            tokens, latency = 480, 29.4
        else:
            draft = ArtifactDraft(
                revision=revision,
                title=f"{board.goal} (Rev {revision} Verified)",
                rto_seconds=rto_target,
                health_check_timeout_ms=verified_timeout,
                rollback_trigger=verified_rollback,
                runbook_steps=[
                    f"1. Confirm pre-flight guard: {ev['EV-02'].value} [EV-02]",
                    f"2. Apply health probe timeout = {verified_timeout} ms [EV-03]",
                    f"3. Execute promotion: {verified_cmd} [EV-05]",
                    f"4. Arm automated rollback: {verified_rollback} [EV-04]",
                    f"5. Validate recovery within {rto_target}s RTO [EV-01]",
                ],
                config_snippet=(
                    f"health_check_timeout_ms: {verified_timeout}\n"
                    f"rto_budget_seconds: {rto_target}\n"
                    f'rollback_trigger: "{verified_rollback}"'
                ),
                validation_checklist=[
                    "Primary write probe returns HTTP 200 within RTO",
                    f"Health probe timeout verified at {verified_timeout} ms [EV-03]",
                    "Automated rollback trigger tested in dry-run [EV-04]",
                ],
                cited_cards=["EV-01", "EV-02", "EV-03", "EV-04", "EV-05"],
            )
            summary = f"Submitted Rev {revision} repair (timeout={verified_timeout}ms, rollback=ARMED)"
            tokens, latency = 410, 24.1

        board.drafts.append(draft)
        board.post_message(
            sender="executor",
            recipient="reviewer",
            message_type="artifact_draft",
            payload_summary=summary,
            token_estimate=tokens,
            latency_ms=latency,
        )
        return draft


class ReviewerAgent:
    """Audits every Executor draft against all 5 Blackboard EvidenceCards."""

    def run(self, board: TeamBlackboard) -> ReviewVerdict:
        draft = board.latest_draft()
        assert draft is not None, "ReviewerAgent requires at least one ArtifactDraft"
        ev = {c.card_id: c for c in board.evidence_cards}

        rto_limit = int(ev["EV-01"].value)
        expected_timeout = int(ev["EV-03"].value)
        expected_rollback = ev["EV-04"].value
        expected_cmd = ev["EV-05"].value

        passed: list[str] = []
        failed: list[str] = []
        fixes: list[str] = []

        if draft.rto_seconds <= rto_limit and "EV-01" in draft.cited_cards:
            passed.append(f"C1: RTO {draft.rto_seconds}s <= {rto_limit}s [EV-01]")
        else:
            failed.append("C1: RTO target missing or exceeds EV-01")
            fixes.append(f"FIX-C1: Set rto_seconds <= {rto_limit} and cite EV-01")

        if "EV-02" in draft.cited_cards and any("EV-02" in s for s in draft.runbook_steps):
            passed.append("C2: Pre-flight guard verified [EV-02]")
        else:
            failed.append("C2: Missing pre-flight guard from EV-02")
            fixes.append("FIX-C2: Include EV-02 pre-flight guard in runbook_steps")

        if draft.health_check_timeout_ms == expected_timeout and "EV-03" in draft.cited_cards:
            passed.append(f"C3: Health timeout == {expected_timeout} ms [EV-03]")
        else:
            failed.append(
                f"C3: Stale timeout {draft.health_check_timeout_ms} ms != {expected_timeout} ms [EV-03]"
            )
            fixes.append(
                f"FIX-C3: Replace health_check_timeout_ms {draft.health_check_timeout_ms} with {expected_timeout} ms from EV-03"
            )

        if draft.rollback_trigger.strip() == expected_rollback and "EV-04" in draft.cited_cards:
            passed.append("C4: Automated rollback trigger armed [EV-04]")
        else:
            failed.append("C4: Automated rollback trigger missing [EV-04]")
            fixes.append("FIX-C4: Add exact rollback_trigger from EV-04")

        if any(expected_cmd in s for s in draft.runbook_steps) and "EV-05" in draft.cited_cards:
            passed.append("C5: Exact promotion command cited [EV-05]")
        else:
            failed.append("C5: Missing exact promotion command from EV-05")
            fixes.append("FIX-C5: Include exact command from EV-05")

        score = round(len(passed) / 5.0, 2)
        decision = "APPROVED" if score >= 0.95 and not failed else "REJECTED"
        summary = (
            f"Rev {draft.revision} {decision} (score={score:.2f}, "
            f"passed={len(passed)}/5, fixes={len(fixes)})"
        )
        verdict = ReviewVerdict(
            revision=draft.revision,
            decision=decision,
            score=score,
            passed_criteria=passed,
            failed_criteria=failed,
            required_fixes=fixes,
            summary=summary,
        )
        board.verdicts.append(verdict)
        board.post_message(
            sender="reviewer",
            recipient="orchestrator" if decision == "APPROVED" else "executor",
            message_type="review_verdict",
            payload_summary=summary,
            token_estimate=260,
            latency_ms=16.5,
        )
        return verdict
