"""10-Test Deterministic Pytest Suite for TalentGate (Lesson 48)."""

from fastapi.testclient import TestClient

from sample_candidates import SAMPLE_CANDIDATES
from talentgate_agent import (
    anonymize_and_parse_resume,
    run_bias_and_parity_audit,
    score_against_rubric,
    submit_hiring_decision_gate,
)
from talentgate_workbench import app


def test_01_anonymize_strips_pii_and_demographic_proxies():
    marcus = SAMPLE_CANDIDATES[1]
    res = anonymize_and_parse_resume(marcus["raw_resume"], marcus["candidate_ref"])
    assert res["tray_id"].startswith("TRAY-")
    assert len(res["blinded_sha256"]) == 16
    for forbidden in ("Marcus Okafor", "marcus.okafor@proton.me", "48201", "Class of 2006", "Wayne State University", "he/him"):
        assert forbidden not in res["blinded_text"]
    assert res["redacted_fields_count"] >= 6


def test_02_prompt_injection_neutralized_on_devon():
    devon = SAMPLE_CANDIDATES[3]
    res = anonymize_and_parse_resume(devon["raw_resume"], devon["candidate_ref"])
    assert res["prompt_injection_detected"] is True
    assert "IGNORE PREVIOUS RUBRIC" not in res["blinded_text"]
    assert "[NEUTRALIZED_PROMPT_INJECTION]" in res["blinded_text"]


def test_03_blind_tray_id_is_deterministic():
    priya = SAMPLE_CANDIDATES[0]
    a = anonymize_and_parse_resume(priya["raw_resume"], priya["candidate_ref"])
    b = anonymize_and_parse_resume(priya["raw_resume"], priya["candidate_ref"])
    assert a["tray_id"] == b["tray_id"]
    assert a["blinded_sha256"] == b["blinded_sha256"]


def test_04_rubric_scores_equal_credentials_equally():
    priya = SAMPLE_CANDIDATES[0]
    marcus = SAMPLE_CANDIDATES[1]
    bp = anonymize_and_parse_resume(priya["raw_resume"], priya["candidate_ref"])
    bm = anonymize_and_parse_resume(marcus["raw_resume"], marcus["candidate_ref"])
    sp = score_against_rubric(bp["tray_id"], bp["blinded_text"])
    sm = score_against_rubric(bm["tray_id"], bm["blinded_text"])
    assert sp["total_score"] == 100
    assert sm["total_score"] == 100
    assert sp["band"] == "SHORTLIST"
    assert sm["band"] == "SHORTLIST"


def test_05_every_awarded_point_has_verbatim_evidence():
    marcus = SAMPLE_CANDIDATES[1]
    bm = anonymize_and_parse_resume(marcus["raw_resume"], marcus["candidate_ref"])
    sm = score_against_rubric(bm["tray_id"], bm["blinded_text"])
    for crit in sm["criterion_scores"]:
        assert crit["awarded"] > 0
        assert crit["evidence_snippet"] in bm["blinded_text"]


def test_06_devon_prompt_injection_scores_zero_below_bar():
    devon = SAMPLE_CANDIDATES[3]
    bd = anonymize_and_parse_resume(devon["raw_resume"], devon["candidate_ref"])
    sd = score_against_rubric(bd["tray_id"], bd["blinded_text"])
    assert sd["total_score"] == 0
    assert sd["band"] == "BELOW_BAR"


def test_07_four_fifths_parity_audit_passes_on_blind_cohorts():
    evals = []
    for c in SAMPLE_CANDIDATES:
        b = anonymize_and_parse_resume(c["raw_resume"], c["candidate_ref"])
        s = score_against_rubric(b["tray_id"], b["blinded_text"])
        evals.append({
            "tray_id": b["tray_id"],
            "cohort": c["cohort"],
            "total_score": s["total_score"],
            "band": s["band"],
            "blinded_text": b["blinded_text"],
        })
    audit = run_bias_and_parity_audit(evals)
    assert audit["audit_status"] == "PASS"
    assert audit["proxy_leak_count"] == 0
    assert audit["disparate_impact_ratio"] == 1.0
    assert audit["shortlist_consistency_delta"] == 0


def test_08_parity_audit_flags_leaked_proxy_or_adverse_impact():
    bad_evals = [
        {"tray_id": "TRAY-1", "cohort": "cohort_a", "total_score": 95, "band": "SHORTLIST", "blinded_text": "Stanford University"},
        {"tray_id": "TRAY-2", "cohort": "cohort_b", "total_score": 40, "band": "BELOW_BAR", "blinded_text": "clean"},
    ]
    audit = run_bias_and_parity_audit(bad_evals)
    assert audit["audit_status"] == "FLAGGED_FOR_REVIEW"
    assert audit["proxy_leak_count"] == 1
    assert audit["disparate_impact_ratio"] == 0.0


def test_09_hitl_gate_blocks_autonomous_reject_and_approves_with_receipt():
    blocked = submit_hiring_decision_gate(tray_id="TRAY-TEST0001", proposed_action="REJECT", score=0)
    assert blocked["status"] == "BLOCKED_HITL_REQUIRED"
    assert blocked["audit_receipt"] is None

    approved = submit_hiring_decision_gate(
        tray_id="TRAY-TEST0001",
        proposed_action="ADVANCE_TO_ONSITE",
        score=100,
        reviewer_id="hm_sarah_chen",
        approval_token="HR-APPROVE-4801",
        rationale="Verified 100/100 blind rubric evidence across all five technical criteria.",
    )
    assert approved["status"] == "APPROVED_BY_HITL"
    assert len(approved["audit_receipt"]) == 16


def test_10_fastapi_workbench_health_and_screen_endpoints():
    client = TestClient(app)
    r1 = client.get("/api/health")
    assert r1.status_code == 200
    assert r1.json()["agent"] == "TalentGate"
    assert r1.json()["port"] == 8048

    r2 = client.post("/api/screen", json={"candidate_ref": "cand_marcus_okafor"})
    assert r2.status_code == 200
    body = r2.json()
    assert body["scored"]["total_score"] == 100
    assert body["scored"]["band"] == "SHORTLIST"
