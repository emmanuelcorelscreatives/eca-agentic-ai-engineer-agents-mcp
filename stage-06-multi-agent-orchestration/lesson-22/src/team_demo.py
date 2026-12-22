"""CLI Runner for the Framework-Free 4-Agent Engineering Team."""

from __future__ import annotations

import argparse
from src.team_orchestrator import TeamOrchestrator


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the 4-Agent Team (Planner -> Researcher -> Executor <-> Reviewer)"
    )
    parser.add_argument(
        "--scenario",
        choices=["pg_failover", "payments_rate_limit"],
        default="pg_failover",
        help="Engineering scenario from data/kb/",
    )
    parser.add_argument(
        "--strict-cap",
        type=int,
        default=3,
        help="Maximum Executor <-> Reviewer revisions before halting cleanly",
    )
    args = parser.parse_args()

    orch = TeamOrchestrator(max_revisions=args.strict_cap, max_total_steps=12)
    report = orch.run_mission(scenario_id=args.scenario)
    board = report.blackboard

    print("=" * 74)
    print(f"MISSION: {report.goal}")
    print(f"CORRELATION: {report.correlation_id} | MAX_REVISIONS: {args.strict_cap}")
    print("=" * 74)

    print("\n[BLACKBOARD MESSAGE BUS TRACE]")
    for msg in board.messages:
        print(
            f"  {msg.message_id} | {msg.sender:<12} -> {msg.recipient:<12} | "
            f"{msg.message_type:<15} | {msg.token_estimate:>3} tok | {msg.payload_summary}"
        )

    print("\n[REVIEWER QUALITY GATE HISTORY]")
    for v in board.verdicts:
        print(
            f"  Rev {v.revision}: {v.decision:<8} | score={v.score:.2f} | "
            f"passed={len(v.passed_criteria)}/5 | failed={len(v.failed_criteria)}"
        )
        for fix in v.required_fixes:
            print(f"    -> {fix}")

    print("\n[MISSION SUMMARY]")
    print(
        f"  status={report.final_status} | revisions={report.revisions_run} | "
        f"messages={report.total_messages} | tokens={report.total_tokens} | "
        f"latency={report.total_latency_ms:.1f}ms | final_score={report.final_score:.2f}"
    )
    print("=" * 74)


if __name__ == "__main__":
    main()
