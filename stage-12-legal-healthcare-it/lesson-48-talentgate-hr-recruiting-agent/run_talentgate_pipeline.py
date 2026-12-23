#!/usr/bin/env python3
"""End-to-End TalentGate 4-Tool MCP Pipeline Runner (Lesson 48)."""

from sample_candidates import SAMPLE_CANDIDATES
from talentgate_agent import (
    anonymize_and_parse_resume,
    run_bias_and_parity_audit,
    score_against_rubric,
    submit_hiring_decision_gate,
)


def main() -> None:
    print("=== TALENTGATE 4-TOOL BLIND RECRUITING PIPELINE (JOB-BE-408) ===\n")
    evaluations = []

    for cand in SAMPLE_CANDIDATES:
        blind = anonymize_and_parse_resume(cand["raw_resume"], cand["candidate_ref"])
        scored = score_against_rubric(blind["tray_id"], blind["blinded_text"], "JOB-BE-408")
        ev = {
            "candidate_ref": cand["candidate_ref"],
            "cohort": cand["cohort"],
            "tray_id": blind["tray_id"],
            "redacted_fields_count": blind["redacted_fields_count"],
            "prompt_injection_detected": blind["prompt_injection_detected"],
            "total_score": scored["total_score"],
            "band": scored["band"],
            "blinded_text": blind["blinded_text"],
        }
        evaluations.append(ev)
        inj_note = " | PROMPT_INJECTION_NEUTRALIZED" if blind["prompt_injection_detected"] else ""
        print(
            f"[{blind['tray_id']}] ({cand['cohort']}) redacted={blind['redacted_fields_count']} "
            f"| score={scored['total_score']}/100 -> {scored['band']}{inj_note}"
        )
        for c in scored["criterion_scores"]:
            if c["awarded"] > 0:
                print(f"   + {c['criterion_id']} ({c['awarded']}/{c['max_points']}): {c['evidence_snippet'][:74]}")

    print("\n--- STEP 3: BIAS & FOUR-FIFTHS PARITY AUDIT ---")
    audit = run_bias_and_parity_audit(evaluations)
    print(
        f"AUDIT={audit['audit_status']} | proxy_leaks={audit['proxy_leak_count']} "
        f"| DI_ratio={audit['disparate_impact_ratio']} (min {audit['four_fifths_threshold']}) "
        f"| consistency_delta={audit['shortlist_consistency_delta']} | hash={audit['audit_hash']}"
    )

    print("\n--- STEP 4: HIRING MANAGER HITL DECISION GATE ---")
    marcus_tray = evaluations[1]["tray_id"]
    devon_tray = evaluations[3]["tray_id"]

    blocked = submit_hiring_decision_gate(
        tray_id=devon_tray,
        proposed_action="REJECT",
        score=evaluations[3]["total_score"],
    )
    print(f"[AUTO-REJECT ATTEMPT] tray={devon_tray} -> {blocked['status']} | missing={blocked['missing_requirements']}")

    approved = submit_hiring_decision_gate(
        tray_id=marcus_tray,
        proposed_action="ADVANCE_TO_ONSITE",
        score=evaluations[1]["total_score"],
        reviewer_id="hm_sarah_chen",
        approval_token="HR-APPROVE-4801",
        rationale="Verified 100/100 blind rubric evidence across FastAPI, FastMCP, PostgreSQL, pytest, and K8s.",
    )
    print(
        f"[HITL APPROVED] tray={marcus_tray} -> {approved['status']} "
        f"| action={approved['approved_action']} | reviewer={approved['reviewer_id']} "
        f"| audit_receipt={approved['audit_receipt']}"
    )


if __name__ == "__main__":
    main()
