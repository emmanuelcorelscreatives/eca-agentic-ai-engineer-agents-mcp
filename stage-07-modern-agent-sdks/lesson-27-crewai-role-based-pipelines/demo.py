#!/usr/bin/env python3
"""CLI runner for Lesson 27: CrewAI Role-Based Multi-Agent Collaboration."""

from __future__ import annotations

import argparse
import json
import os
import sys

from crew_pipeline import run_release_crew


def print_run(summary: dict) -> None:
    mode = summary["process_mode"].upper()
    print(f"\n=== CrewAI {mode} Pipeline | Release {summary['release_id']} ===")
    print(f"Elapsed: {summary['elapsed_ms']} ms | Agents: {summary['agent_count']} | Tasks: {summary['task_count']}")
    for t in summary["tasks"]:
        status = "VALIDATED" if t["validated"] else "RAW"
        print(f"  [Task {t['step']}] {t['agent']} -> {t['schema']} ({status})")
        if t["pydantic"]:
            print("   ", json.dumps(t["pydantic"]))
    brief = summary["final_brief"] or {}
    print(f"\nFINAL DECISION: {brief.get('decision', 'UNKNOWN')} (confidence={brief.get('confidence_score')})")
    print(f"SUMMARY: {brief.get('executive_summary', '')}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run CrewAI Release Readiness Pipeline")
    parser.add_argument("--release", default="REL-2026-042", choices=["REL-2026-042", "REL-2026-043"])
    parser.add_argument("--mode", default="sequential", choices=["sequential", "hierarchical", "compare"])
    parser.add_argument("--base-url", default=os.environ.get("OPENAI_API_BASE", "http://127.0.0.1:8027/v1"))
    args = parser.parse_args()

    if args.mode == "compare":
        # Warm up connection pool for a fair apples-to-apples topology benchmark
        run_release_crew(args.release, "sequential", base_url=args.base_url)
        seq = run_release_crew(args.release, "sequential", base_url=args.base_url)
        hier = run_release_crew(args.release, "hierarchical", base_url=args.base_url)
        print_run(seq)
        print_run(hier)
        delta = round(hier["elapsed_ms"] - seq["elapsed_ms"], 1)
        print(f"\n=== Topology Comparison ({args.release}) ===")
        print(f"  Process.sequential   : {seq['elapsed_ms']:>7.1f} ms | Decision: {seq['final_brief']['decision']}")
        print(f"  Process.hierarchical : {hier['elapsed_ms']:>7.1f} ms | Decision: {hier['final_brief']['decision']}")
        print(f"  Manager overhead     : {delta:>+7.1f} ms")
        return 0

    summary = run_release_crew(args.release, args.mode, base_url=args.base_url)
    print_run(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
