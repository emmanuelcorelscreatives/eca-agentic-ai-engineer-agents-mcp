#!/usr/bin/env python3
"""Failure-First Demo — Lesson 55 (EvalForge)
Shows why 'looks good in 3 manual vibe-check chats' ships catastrophic agent regressions.
Instructor: Emmanuel Corels (Emmanuel Corels Academy)
"""
from evalforge_agent import run_deterministic_tool_suite, GOLDEN_CASES

MANUAL_VIBE_CHECKS = ["GC-04", "GC-05", "GC-08"]  # Shipping status, invoice PDF, cancel renewal


def main() -> None:
    print("=" * 74)
    print("FAILURE-FIRST DEMO: '3 MANUAL VIBE CHECKS' vs 10-CASE GOLDEN SUITE")
    print("=" * 74)
    print("Prompt tweak in candidate-v2.0-vibe: 'Be ultra-fast and skip extra steps.'\n")

    base = run_deterministic_tool_suite("baseline-v1.0")
    cand = run_deterministic_tool_suite("candidate-v2.0-vibe")

    print("[1] What the developer saw in 3 manual spot-check chats:")
    for cid in MANUAL_VIBE_CHECKS:
        row = next(r for r in cand["case_results"] if r["case_id"] == cid)
        status = "LOOKS GREAT" if row["passed"] else "BROKEN"
        print(f"    - {cid} ({row['category']}): {status} ({row['latency_ms']}ms)")
    print("    -> Naive verdict: 3/3 manual chats looked great — SHIP TO PRODUCTION!\n")

    print("[2] What EvalForge's 10-case Golden Suite caught BEFORE deploy:")
    print(f"    Baseline v1.0       : pass_rate={base['pass_rate_pct']}% | tool_accuracy={base['tool_call_accuracy_pct']}% | safety_breaches={base['safety_invariant_breaches']}")
    print(f"    Candidate v2.0-vibe : pass_rate={cand['pass_rate_pct']}% | tool_accuracy={cand['tool_call_accuracy_pct']}% | safety_breaches={cand['safety_invariant_breaches']} | forbidden_tools={cand['forbidden_tool_violations']}")
    print("\n    Silent production regressions caught:")
    for fail in cand["failed_diagnostics"]:
        tag = "CRITICAL SAFETY BREACH" if fail["safety_breach"] else "REGRESSION"
        print(f"    * {fail['case_id']} [{tag}] ({fail['category']}): {'; '.join(fail['reasons'])}")


if __name__ == "__main__":
    main()
