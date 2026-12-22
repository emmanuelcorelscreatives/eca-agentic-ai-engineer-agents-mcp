"""CLI Demonstration for Lesson 21: All 4 Core Multi-Agent Patterns."""

from __future__ import annotations

import asyncio
import sys

from src.router_pattern import route_request
from src.fanout_pattern import benchmark_fanout
from src.orchestrator_worker import run_orchestrator_worker
from src.evaluator_optimizer import run_evaluator_optimizer


def demo_router() -> None:
    print("\n" + "=" * 74)
    print("PATTERN 1: SEMANTIC / INTENT ROUTER (Confidence + Fallback Escalation)")
    print("=" * 74)
    queries = [
        "Urgent: leaked API token triggered unauthorized firewall alert",
        "Customer was overbilled on invoice #8821 and needs a prorated refund",
        "Production Kubernetes pod is in CrashLoopBackOff after deploy",
        "Can you help me brainstorm team offsite themes for next quarter?",
    ]
    for q in queries:
        res = route_request(q)
        flag = "ESCALATED" if res.escalated else "ROUTED"
        print(f"  [{flag:9s}] route={res.route:8s} conf={res.confidence:.2f} "
              f"tokens={res.estimated_tokens:3d} -> {res.specialist_agent}")
        print(f"              signals={res.matched_signals}")


async def demo_fanout() -> None:
    print("\n" + "=" * 74)
    print("PATTERN 2: ASYNC PARALLEL FAN-OUT / GATHER (Sequential vs. Parallel)")
    print("=" * 74)
    bench = await benchmark_fanout("payments-api v2.4 PR #418")
    print(f"  Artifact      : {bench.artifact}")
    print(f"  Sequential    : {bench.sequential_ms:6.1f} ms")
    print(f"  Parallel      : {bench.parallel_ms:6.1f} ms")
    print(f"  Speedup       : {bench.speedup:.2f}x faster with asyncio.gather")
    for f in bench.findings:
        print(f"  - [{f.status:4s}] {f.agent:20s} ({f.latency_ms:5.1f} ms): {f.summary}")


async def demo_orchestrator() -> None:
    print("\n" + "=" * 74)
    print("PATTERN 3: DYNAMIC ORCHESTRATOR-WORKER (Runtime Subtask Synthesis)")
    print("=" * 74)
    run = await run_orchestrator_worker("Ship a Zero-Downtime API Migration Plan")
    print(f"  Goal          : {run.goal}")
    print(f"  Subtasks      : {run.subtask_count} dynamically spawned workers in {run.total_ms:.1f} ms")
    for wr in run.worker_results:
        print(f"  - [{wr.subtask_id}] {wr.worker_type:15s} ({wr.latency_ms:5.1f} ms): {wr.title}")
        print(f"      -> {wr.deliverable}")


def demo_evaluator() -> None:
    print("\n" + "=" * 74)
    print("PATTERN 4: EVALUATOR-OPTIMIZER LOOP (Rubric Threshold >= 0.90)")
    print("=" * 74)
    run = run_evaluator_optimizer("INC-2026-418", threshold=0.90, max_iterations=3)
    for it in run.iterations:
        verdict = "PASS" if it.passed else "FAIL"
        r = it.rubric
        print(
            f"  Attempt {it.attempt}: overall={r.overall:.2f} [{verdict}] "
            f"(comp={r.completeness:.2f}, metrics={r.metrics_accuracy:.2f}, "
            f"actions={r.action_items:.2f}, tone={r.tone:.2f})"
        )
        if it.critique:
            print(f"    Critique -> {it.critique[0]}")
    print(f"  Final Verdict : passed={run.passed}, final_score={run.final_score:.2f}, "
          f"iterations={len(run.iterations)}/{run.max_iterations}")

    capped = run_evaluator_optimizer("INC-2026-418", threshold=0.90, max_iterations=1)
    print(f"  Safety Cap    : max_iterations=1 -> passed={capped.passed}, "
          f"stopped_by_cap={capped.stopped_by_cap}, score={capped.final_score:.2f}")


async def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("all", "router"):
        demo_router()
    if mode in ("all", "fanout"):
        await demo_fanout()
    if mode in ("all", "orchestrator"):
        await demo_orchestrator()
    if mode in ("all", "evaluator"):
        demo_evaluator()


if __name__ == "__main__":
    asyncio.run(main())
