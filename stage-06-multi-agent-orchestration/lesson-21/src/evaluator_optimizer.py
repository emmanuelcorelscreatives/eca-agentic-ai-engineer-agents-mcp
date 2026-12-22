"""Pattern 4: Evaluator-Optimizer Loop with Multi-Criteria Rubric & Safety Cap."""

from __future__ import annotations

from dataclasses import dataclass, asdict


PASS_THRESHOLD = 0.90


@dataclass
class RubricBreakdown:
    completeness: float
    metrics_accuracy: float
    action_items: float
    tone: float
    overall: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class IterationRecord:
    attempt: int
    draft: str
    rubric: RubricBreakdown
    passed: bool
    critique: list[str]

    def to_dict(self) -> dict:
        return {
            "attempt": self.attempt,
            "draft": self.draft,
            "rubric": self.rubric.to_dict(),
            "passed": self.passed,
            "critique": self.critique,
        }


@dataclass
class OptimizationRun:
    incident_id: str
    threshold: float
    max_iterations: int
    passed: bool
    stopped_by_cap: bool
    final_score: float
    iterations: list[IterationRecord]

    def to_dict(self) -> dict:
        return {
            "incident_id": self.incident_id,
            "threshold": self.threshold,
            "max_iterations": self.max_iterations,
            "passed": self.passed,
            "stopped_by_cap": self.stopped_by_cap,
            "final_score": self.final_score,
            "iterations": [it.to_dict() for it in self.iterations],
        }


def generate_or_optimize_draft(incident_id: str, attempt: int, critique: list[str]) -> str:
    """Generator / Optimizer produces progressively stronger drafts using critique."""
    if attempt == 1:
        return (
            f"Incident {incident_id}: Checkout API slowed down earlier today. "
            "The team restarted some servers and things look okay now."
        )
    if attempt == 2:
        return (
            f"Incident {incident_id} Postmortem: Checkout API hit 4.8% 5xx errors "
            "for 14 minutes (09:12-09:26 UTC) due to connection pool exhaustion after "
            "deploy #418. Traffic recovered after rolling back to #417. "
            "We need to look at pool limits soon."
        )
    return (
        f"Incident {incident_id} Postmortem (Blameless): Between 09:12 and 09:26 UTC "
        "(14 minutes), Checkout API experienced a 4.8% 5xx error spike and 1,420ms p99 "
        "latency caused by PgBouncer connection pool exhaustion introduced in deploy #418. "
        "Root Cause: max_client_conn stayed at 200 after doubling worker pods. "
        "Mitigation: Rolled back to #417 at 09:24 UTC; full recovery confirmed at 09:26 UTC. "
        "Action Items: (1) Owner: SRE Team — raise pool cap & add saturation alert by Dec 26; "
        "(2) Owner: Platform Team — add load-test gate to CI pipeline by Dec 29."
    )


def evaluate_draft(draft: str, threshold: float = PASS_THRESHOLD) -> tuple[RubricBreakdown, bool, list[str]]:
    """Independent Evaluator scores the draft across 4 weighted rubric criteria."""
    lower = draft.lower()
    critique: list[str] = []

    # 1. Completeness (root cause + mitigation + timeframe)
    comp_hits = sum(1 for k in ("root cause", "mitigation", "utc", "postmortem") if k in lower)
    completeness = round(0.45 + comp_hits * 0.13, 2)
    completeness = min(0.97, completeness)
    if completeness < 0.90:
        critique.append("Add explicit Root Cause, Mitigation, and exact UTC timeframe.")

    # 2. Metrics Accuracy (error rate + duration + latency/deploy)
    metric_hits = sum(1 for k in ("4.8%", "14 minutes", "1,420ms", "#418") if k in lower)
    metrics_accuracy = round(0.40 + metric_hits * 0.145, 2)
    metrics_accuracy = min(0.98, metrics_accuracy)
    if metrics_accuracy < 0.90:
        critique.append("Include exact metrics: 4.8% 5xx rate, 14-minute duration, and 1,420ms p99.")

    # 3. Action Items (owners + due dates)
    action_hits = sum(1 for k in ("action items", "owner:", "dec 26", "dec 29") if k in lower)
    action_items = round(0.35 + action_hits * 0.155, 2)
    action_items = min(0.97, action_items)
    if action_items < 0.90:
        critique.append("Specify concrete Action Items with named owners and target due dates.")

    # 4. Tone (blameless, professional, no vague filler)
    tone = 0.94 if ("blameless" in lower and "things look okay" not in lower) else (
        0.82 if "things look okay" not in lower else 0.68
    )
    if tone < 0.90:
        critique.append("Use a crisp, blameless engineering tone without vague phrases.")

    overall = round((completeness + metrics_accuracy + action_items + tone) / 4.0, 2)
    passed = overall >= threshold
    return (
        RubricBreakdown(
            completeness=completeness,
            metrics_accuracy=metrics_accuracy,
            action_items=action_items,
            tone=tone,
            overall=overall,
        ),
        passed,
        critique,
    )


def run_evaluator_optimizer(
    incident_id: str = "INC-2026-418",
    threshold: float = PASS_THRESHOLD,
    max_iterations: int = 3,
) -> OptimizationRun:
    """Iterate Generator -> Evaluator -> Optimizer until score >= threshold or cap reached."""
    iterations: list[IterationRecord] = []
    critique: list[str] = []
    passed = False

    for attempt in range(1, max_iterations + 1):
        draft = generate_or_optimize_draft(incident_id, attempt, critique)
        rubric, passed, critique = evaluate_draft(draft, threshold=threshold)
        iterations.append(
            IterationRecord(
                attempt=attempt,
                draft=draft,
                rubric=rubric,
                passed=passed,
                critique=critique,
            )
        )
        if passed:
            break

    final_score = iterations[-1].rubric.overall if iterations else 0.0
    stopped_by_cap = not passed and len(iterations) >= max_iterations
    return OptimizationRun(
        incident_id=incident_id,
        threshold=threshold,
        max_iterations=max_iterations,
        passed=passed,
        stopped_by_cap=stopped_by_cap,
        final_score=final_score,
        iterations=iterations,
    )
