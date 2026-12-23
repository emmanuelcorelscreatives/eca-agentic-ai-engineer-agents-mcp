"""Automated 10-test pytest suite for MediVault (Lesson 46)."""

from pathlib import Path
from fastapi.testclient import TestClient

from medivault_agent import (
    enforce_clinician_signoff_gate,
    generate_deidentified_soap_note,
    scan_and_redact_phi,
    verify_zero_phi_egress_gate,
)
from medivault_workbench import app

INTAKE_TEXT = (Path(__file__).resolve().parent.parent / "patient_intake_raw.txt").read_text(encoding="utf-8")


def test_01_raw_intake_blocked_by_egress_gate():
    res = verify_zero_phi_egress_gate(INTAKE_TEXT)
    assert res["cleared_for_egress"] is False
    assert res["decision"] == "BLOCKED — PHI LEAK DETECTED"
    assert res["residual_phi_count"] == 8


def test_02_scan_and_redact_removes_all_8_phi_classes():
    res = scan_and_redact_phi(INTAKE_TEXT, vault_session_id="TEST-01")
    assert res["phi_entities_redacted"] == 8
    assert res["vault_stored_locally"] is True
    for raw in ["Elena Morales", "900-42-7819", "MRN-482910", "04/19/1984", "(555) 239-4810", "elena.morales.test@example.org", "BCBS-TX-9948120"]:
        assert raw not in res["redacted_text"]
    assert "[NAME_01]" in res["redacted_text"]
    assert "[SSN_01]" in res["redacted_text"]


def test_03_egress_gate_clears_redacted_payload():
    red = scan_and_redact_phi(INTAKE_TEXT, vault_session_id="TEST-02")
    gate = verify_zero_phi_egress_gate(red["redacted_text"])
    assert gate["cleared_for_egress"] is True
    assert gate["decision"] == "CLEARED_FOR_EGRESS"
    assert gate["residual_phi_count"] == 0
    assert gate["egress_clearance_token"].startswith("EGRESS-OK-")


def test_04_egress_gate_blocks_single_surviving_ssn():
    tampered = "Patient [NAME_01] has fever 101.8 F. Accidental SSN 900-42-7819 leaked."
    gate = verify_zero_phi_egress_gate(tampered)
    assert gate["cleared_for_egress"] is False
    assert gate["residual_phi_count"] >= 1


def test_05_soap_rejects_unverified_or_forged_token():
    red = scan_and_redact_phi(INTAKE_TEXT, vault_session_id="TEST-03")
    res = generate_deidentified_soap_note(red["redacted_text"], "EGRESS-OK-FORGED0000")
    assert res["status"] == "REJECTED_UNVERIFIED_PAYLOAD"
    assert res["soap_note"] is None


def test_06_soap_generates_accurate_vitals_and_allergy_without_phi():
    red = scan_and_redact_phi(INTAKE_TEXT, vault_session_id="TEST-04")
    gate = verify_zero_phi_egress_gate(red["redacted_text"])
    res = generate_deidentified_soap_note(red["redacted_text"], gate["egress_clearance_token"])
    assert res["status"] == "SOAP_DRAFT_READY"
    soap = res["soap_note"]
    assert soap["patient_token"] == "[NAME_01]"
    assert soap["raw_phi_exposed"] == 0
    assert "Penicillin" in soap["critical_allergy_alert"]
    assert soap["vitals"]["blood_pressure"] == "128/82 mmHg"
    assert soap["vitals"]["temperature"] == "101.8 F"
    assert "Elena Morales" not in str(soap)


def test_07_clinician_gate_blocks_autonomous_ehr_write():
    red = scan_and_redact_phi(INTAKE_TEXT, vault_session_id="TEST-05")
    gate = verify_zero_phi_egress_gate(red["redacted_text"])
    soap = generate_deidentified_soap_note(red["redacted_text"], gate["egress_clearance_token"])["soap_note"]
    hold = enforce_clinician_signoff_gate(soap, clinician_approved=False)
    assert hold["status"] == "PENDING_CLINICIAN_REVIEW"
    assert hold["ehr_write_permitted"] is False
    assert hold["signoff_receipt_sha256"] is None


def test_08_clinician_gate_approves_with_receipt_and_local_rehydration():
    red = scan_and_redact_phi(INTAKE_TEXT, vault_session_id="TEST-06")
    gate = verify_zero_phi_egress_gate(red["redacted_text"])
    soap = generate_deidentified_soap_note(red["redacted_text"], gate["egress_clearance_token"])["soap_note"]
    ok = enforce_clinician_signoff_gate(
        soap,
        clinician_approved=True,
        clinician_id="MD-NPI-1098472615",
        rehydrate_locally=True,
        vault_session_id="TEST-06",
    )
    assert ok["status"] == "CLINICIAN_APPROVED"
    assert ok["ehr_write_permitted"] is True
    assert len(ok["signoff_receipt_sha256"]) == 16
    assert ok["rehydrated_patient_header"]["patient_name"] == "Elena Morales"
    assert ok["rehydrated_patient_header"]["boundary"] == "TRUSTED_LOCAL_EHR_ONLY"


def test_09_workbench_snapshot_endpoint_returns_cleared_state():
    client = TestClient(app)
    r = client.get("/api/snapshot")
    assert r.status_code == 200
    data = r.json()
    assert data["raw_gate"]["residual_phi_count"] == 8
    assert data["cleared_gate"]["decision"] == "CLEARED_FOR_EGRESS"
    assert data["signoff"]["status"] == "PENDING_CLINICIAN_REVIEW"


def test_10_workbench_signoff_and_reset_endpoints():
    client = TestClient(app)
    r = client.post("/api/signoff", json={"clinician_id": "MD-NPI-1098472615", "rehydrate_locally": True})
    assert r.status_code == 200
    assert r.json()["status"] == "CLINICIAN_APPROVED"
    rst = client.post("/api/reset")
    assert rst.status_code == 200
    assert rst.json()["signoff"] == "PENDING_CLINICIAN_REVIEW"
