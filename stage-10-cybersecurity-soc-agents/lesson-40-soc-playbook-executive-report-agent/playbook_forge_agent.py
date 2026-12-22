#!/usr/bin/env python3
"""PlaybookForge Evaluator-Optimizer Agent CLI.
Runs the 4-tool MCP pipeline with a strict max_iterations=3 safety cap
and persists full iteration history for the live FastAPI workbench (:8040)."""

import argparse
import json
from pathlib import Path
from mcp_playbook_server import (
    OUT_DIR,
    draft_soc_playbook_and_brief,
    evaluate_report_against_rubric,
    load_incident_evidence,
    stage_approved_incident_package,
)


def run_evaluator_optimizer(incident_id: str = "INC-2026-8421", max_iterations: int = 3) -> dict:
    audit_path = OUT_DIR / "audit_log.json"
    if audit_path.exists():
        audit_path.unlink()

    evidence = json.loads(load_incident_evidence(incident_id))
    history = []
    feedback = ""
    staged_result = None

    for iteration in range(1, max_iterations + 1):
        draft_str = draft_soc_playbook_and_brief(incident_id, iteration=iteration, feedback=feedback)
        eval_str = evaluate_report_against_rubric(incident_id, draft_str)
        draft = json.loads(draft_str)
        evaluation = json.loads(eval_str)
        history.append({"draft": draft, "evaluation": evaluation})

        if evaluation["passed"]:
            staged_result = json.loads(
                stage_approved_incident_package(incident_id, draft_str, eval_str)
            )
            break
        feedback = "; ".join(evaluation["defects"])

    run_state = {
        "incident_id": incident_id,
        "max_iterations": max_iterations,
        "iterations_used": len(history),
        "evidence": evidence,
        "history": history,
        "staged": staged_result,
    }
    (OUT_DIR / "latest_run.json").write_text(json.dumps(run_state, indent=2), encoding="utf-8")
    return run_state


def main() -> None:
    parser = argparse.ArgumentParser(description="PlaybookForge Evaluator-Optimizer Agent")
    parser.add_argument("--incident", default="INC-2026-8421")
    parser.add_argument("--max-iterations", type=int, default=3)
    parser.add_argument("--reset", action="store_true", help="Reset and regenerate clean state")
    args = parser.parse_args()

    state = run_evaluator_optimizer(args.incident, max_iterations=args.max_iterations)
    print("=" * 74)
    print(f"PLAYBOOKFORGE EVALUATOR-OPTIMIZER LOOP :: {state['incident_id']}")
    print(f"Evidence SHA-256 Digest : {state['evidence']['evidence_digest_sha256']}  |  Max Iterations: {state['max_iterations']}")
    print("=" * 74)
    for item in state["history"]:
        ev = item["evaluation"]
        print(f"Iteration v{ev['iteration']} -> Score: {ev['score']}/100 [{ev['status']}]  Breakdown: {ev['breakdown']}")
        for d in ev["defects"]:
            print(f"   - Defect: {d}")
    print("-" * 74)
    final_steps = state["history"][-1]["draft"]["playbook_steps"]
    auto_n = sum(1 for s in final_steps if s["approval_state"] == "AUTO_APPROVED")
    gate_n = sum(1 for s in final_steps if s["approval_state"] == "PENDING_HUMAN_APPROVAL")
    print(f"Playbook Actions : {auto_n} AUTO_APPROVED (LOW) | {gate_n} PENDING_HUMAN_APPROVAL (HIGH)")
    print(f"Staged Package   : {state['staged']['staged']} -> {Path(state['staged']['brief_path']).name}")
    print("=" * 74)


if __name__ == "__main__":
    main()
