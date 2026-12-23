"""Automated pytest suite for ClauseGuard (Stage 12, Lesson 45)."""
from fastapi.testclient import TestClient

from clauseguard_agent import (
    DEFAULT_MSA,
    DEFAULT_PLAYBOOK,
    enforce_gate_core,
    evaluate_compliance_core,
    extract_clauses_core,
    generate_redlines_core,
)
from clauseguard_workbench import app


def test_extract_eight_clauses_with_sha256():
    ext = extract_clauses_core(str(DEFAULT_MSA))
    assert ext["clause_count"] == 8
    assert [c["clause_id"] for c in ext["clauses"]] == [f"CL-{i:02d}" for i in range(1, 9)]
    assert all(len(c["sha256"]) == 12 for c in ext["clauses"])


def test_clause_fingerprints_are_deterministic():
    first = extract_clauses_core(str(DEFAULT_MSA))
    second = extract_clauses_core(str(DEFAULT_MSA))
    assert first["document_sha256"] == second["document_sha256"]
    assert [c["sha256"] for c in first["clauses"]] == [c["sha256"] for c in second["clauses"]]


def test_policy_compliance_catches_all_five_violations():
    ext = extract_clauses_core(str(DEFAULT_MSA))
    ev = evaluate_compliance_core(ext, str(DEFAULT_PLAYBOOK))
    assert ev["risk_score"] == 92
    assert ev["overall_rating"] == "CRITICAL"
    assert ev["failed_clause_count"] == 5
    assert ev["passed_clause_count"] == 3
    assert ev["severity_counts"] == {"CRITICAL": 3, "HIGH": 1, "MEDIUM": 1, "LOW": 3}


def test_critical_clauses_identify_exact_policies():
    ext = extract_clauses_core(str(DEFAULT_MSA))
    ev = evaluate_compliance_core(ext, str(DEFAULT_PLAYBOOK))
    critical_ids = {f["clause_id"]: f["policy_id"] for f in ev["findings"] if f["severity"] == "CRITICAL"}
    assert critical_ids == {
        "CL-03": "POL-LIAB-01",
        "CL-04": "POL-BREACH-02",
        "CL-06": "POL-IP-04",
    }


def test_generate_redlines_posture_and_fallbacks():
    ext = extract_clauses_core(str(DEFAULT_MSA))
    ev = evaluate_compliance_core(ext, str(DEFAULT_PLAYBOOK))
    red = generate_redlines_core(ev, str(DEFAULT_PLAYBOOK))
    assert red["redline_count"] == 5
    assert red["must_fix_count"] == 4
    assert red["fallback_count"] == 1
    for item in red["redlines"]:
        assert item["strike_through"] != item["approved_replacement"]
        assert len(item["approved_replacement"]) > 40


def test_gate_blocks_raw_vendor_msa():
    ext = extract_clauses_core(str(DEFAULT_MSA))
    ev = evaluate_compliance_core(ext, str(DEFAULT_PLAYBOOK))
    gate = enforce_gate_core(ev, redlines_applied=False)
    assert gate["signature_allowed"] is False
    assert "BLOCKED" in gate["gate_status"]
    assert gate["unresolved_critical"] == 3
    assert gate["packet_sha256"] is None


def test_gate_blocks_without_human_counsel_name():
    ext = extract_clauses_core(str(DEFAULT_MSA))
    ev = evaluate_compliance_core(ext, str(DEFAULT_PLAYBOOK))
    gate = enforce_gate_core(ev, redlines_applied=True, counsel_reviewer="")
    assert gate["signature_allowed"] is False
    assert "COUNSEL SIGN-OFF NAME REQUIRED" in gate["gate_status"]


def test_gate_approves_with_redlines_and_signs_packet():
    ext = extract_clauses_core(str(DEFAULT_MSA))
    ev = evaluate_compliance_core(ext, str(DEFAULT_PLAYBOOK))
    gate = enforce_gate_core(
        ev,
        redlines_applied=True,
        counsel_reviewer="Elena Vance, Senior Commercial Counsel",
    )
    assert gate["signature_allowed"] is True
    assert gate["gate_status"] == "APPROVED_WITH_REDLINES"
    assert gate["risk_score_before"] == 92
    assert gate["risk_score_after"] == 0
    assert gate["unresolved_critical"] == 0
    assert len(gate["packet_sha256"]) == 16


def test_workbench_api_snapshot_and_approval_flow():
    client = TestClient(app)
    r_reset = client.post("/api/reset")
    assert r_reset.status_code == 200
    snap = r_reset.json()
    assert snap["gate"]["signature_allowed"] is False
    assert snap["evaluation"]["risk_score"] == 92

    r_ok = client.post(
        "/api/apply-redlines",
        json={"redlines_applied": True, "counsel_reviewer": "Elena Vance, Senior Commercial Counsel"},
    )
    assert r_ok.status_code == 200
    approved = r_ok.json()
    assert approved["gate"]["signature_allowed"] is True
    assert approved["gate"]["risk_score_after"] == 0
    assert approved["gate"]["packet_sha256"] is not None


def test_workbench_html_serves_cleanly():
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert "ClauseGuard" in res.text
    assert "Apply Approved Redlines" in res.text
