"""Pattern 3: Dynamic Orchestrator-Worker (Runtime Decomposition, Dispatch & Synthesis)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, asdict
import time


@dataclass
class SubtaskSpec:
    subtask_id: str
    worker_type: str
    title: str
    objective: str


@dataclass
class WorkerResult:
    subtask_id: str
    worker_type: str
    title: str
    deliverable: str
    latency_ms: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class OrchestrationRun:
    goal: str
    subtask_count: int
    total_ms: float
    worker_results: list[WorkerResult]
    synthesized_plan: str

    def to_dict(self) -> dict:
        return {
            "goal": self.goal,
            "subtask_count": self.subtask_count,
            "total_ms": self.total_ms,
            "worker_results": [w.to_dict() for w in self.worker_results],
            "synthesized_plan": self.synthesized_plan,
        }


def decompose_goal(goal: str) -> list[SubtaskSpec]:
    """Orchestrator inspects the goal and dynamically emits typed subtasks."""
    lower = goal.lower()
    subtasks: list[SubtaskSpec] = []

    if any(k in lower for k in ("migration", "api", "schema", "database", "zero-downtime")):
        subtasks.extend([
            SubtaskSpec(
                subtask_id="ST-01",
                worker_type="SchemaWorker",
                title="Expand-and-Contract Schema Plan",
                objective="Add backward-compatible v2 columns and dual-write triggers.",
            ),
            SubtaskSpec(
                subtask_id="ST-02",
                worker_type="TrafficWorker",
                title="Canary Traffic Cutover",
                objective="Shift 5% -> 25% -> 100% of API traffic with automated health gates.",
            ),
            SubtaskSpec(
                subtask_id="ST-03",
                worker_type="RollbackWorker",
                title="Instant Rollback Runbook",
                objective="Preserve v1 read path and single-command DNS/mesh revert.",
            ),
            SubtaskSpec(
                subtask_id="ST-04",
                worker_type="TelemetryWorker",
                title="SLO & Error-Budget Alerts",
                objective="Track p99 latency, 5xx rate, and parity diffs during cutover.",
            ),
        ])
    elif any(k in lower for k in ("launch", "product", "release", "feature")):
        subtasks.extend([
            SubtaskSpec(
                subtask_id="ST-01",
                worker_type="ArchitectureWorker",
                title="Release Readiness Checklist",
                objective="Verify feature flags, load-test ceilings, and dependency pins.",
            ),
            SubtaskSpec(
                subtask_id="ST-02",
                worker_type="DocsWorker",
                title="Customer & API Changelog",
                objective="Draft migration notes and SDK upgrade examples.",
            ),
            SubtaskSpec(
                subtask_id="ST-03",
                worker_type="SupportWorker",
                title="Support Escalation Playbook",
                objective="Prepare known-issues FAQ and on-call routing table.",
            ),
        ])
    else:
        subtasks.extend([
            SubtaskSpec(
                subtask_id="ST-01",
                worker_type="ResearchWorker",
                title="Requirements & Constraints Audit",
                objective=f"Identify dependencies and risks for: {goal}",
            ),
            SubtaskSpec(
                subtask_id="ST-02",
                worker_type="ExecutionWorker",
                title="Step-by-Step Implementation Plan",
                objective="Outline concrete engineering milestones and owners.",
            ),
            SubtaskSpec(
                subtask_id="ST-03",
                worker_type="ValidationWorker",
                title="Verification & Sign-Off Gates",
                objective="Define automated tests and production acceptance checks.",
            ),
        ])

    return subtasks


async def execute_worker(spec: SubtaskSpec, delay_s: float = 0.08) -> WorkerResult:
    """Stateless specialist worker executes one narrow subtask."""
    t0 = time.perf_counter()
    await asyncio.sleep(delay_s)
    deliverables = {
        "SchemaWorker": "Dual-write v1/v2 columns deployed; backfill verified with 0 row drift.",
        "TrafficWorker": "Weighted canary mesh configured (5% -> 25% -> 100%) with <0.1% 5xx gate.",
        "RollbackWorker": "One-command Envoy route flip restores v1 traffic in under 10 seconds.",
        "TelemetryWorker": "Prometheus alerts wired for p99 > 180ms and shadow-diff mismatch > 0.",
        "ArchitectureWorker": "Load test passed at 3x peak RPS; feature flag kill-switch verified.",
        "DocsWorker": "Published v2 OpenAPI diff and copy-paste Python/TypeScript upgrade guide.",
        "SupportWorker": "Tier-1 FAQ and PagerDuty escalation matrix synced to #launch-ops.",
    }
    output = deliverables.get(
        spec.worker_type,
        f"Completed {spec.title}: {spec.objective}",
    )
    elapsed = round((time.perf_counter() - t0) * 1000, 1)
    return WorkerResult(
        subtask_id=spec.subtask_id,
        worker_type=spec.worker_type,
        title=spec.title,
        deliverable=output,
        latency_ms=elapsed,
    )


async def run_orchestrator_worker(
    goal: str = "Ship a Zero-Downtime API Migration Plan",
) -> OrchestrationRun:
    """Decompose goal -> fan out to dynamic workers -> synthesize attributed final plan."""
    t0 = time.perf_counter()
    subtasks = decompose_goal(goal)
    worker_results = list(
        await asyncio.gather(*(execute_worker(st, 0.07 + idx * 0.02) for idx, st in enumerate(subtasks)))
    )
    lines = [f"Unified Plan for: {goal}"]
    for wr in worker_results:
        lines.append(f"- [{wr.subtask_id} | {wr.worker_type}] {wr.title}: {wr.deliverable}")
    total_ms = round((time.perf_counter() - t0) * 1000, 1)
    return OrchestrationRun(
        goal=goal,
        subtask_count=len(worker_results),
        total_ms=total_ms,
        worker_results=worker_results,
        synthesized_plan="\n".join(lines),
    )
