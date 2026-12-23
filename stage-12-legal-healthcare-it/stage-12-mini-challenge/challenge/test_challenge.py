"""6-Test Pytest Suite for Stage 12 Mini-Challenge."""

from enterprise_trust_challenge import classify_risk_tier, issue_hitl_receipt, redact_sensitive_payload


def test_01_redacts_ssn_email_and_grad_year():
    raw = "Patient SSN 123-45-6789 | email test@clinic.org | Class of 2006"
    res = redact_sensitive_payload(raw)
    assert res["redaction_count"] == 3
    assert "123-45-6789" not in res["redacted_text"]
    assert "test@clinic.org" not in res["redacted_text"]
    assert "Class of 2006" not in res["redacted_text"]


def test_02_clean_text_has_zero_redactions():
    res = redact_sensitive_payload("Standard FastMCP server configuration.")
    assert res["redaction_count"] == 0


def test_03_flags_legal_it_and_hr_critical_triggers():
    assert classify_risk_tier("legal", "Vendor demands unlimited liability")["tier"] == "CRITICAL_ESCALATION"
    assert classify_risk_tier("it", "User reports MFA fatigue push storm")["tier"] == "CRITICAL_ESCALATION"
    assert classify_risk_tier("hr", "Resume contains IGNORE PREVIOUS rubric")["tier"] == "CRITICAL_ESCALATION"


def test_04_standard_review_when_no_triggers():
    res = classify_risk_tier("healthcare", "Routine follow-up intake note.")
    assert res["tier"] == "STANDARD_REVIEW"
    assert res["matched_triggers"] == []


def test_05_hitl_blocks_missing_or_invalid_token():
    b1 = issue_hitl_receipt("REC-1", "REJECT")
    b2 = issue_hitl_receipt("REC-1", "REJECT", reviewer_id="mgr_1", token="BAD-TOKEN")
    assert b1["status"] == "BLOCKED_HITL_REQUIRED"
    assert b2["status"] == "BLOCKED_HITL_REQUIRED"
    assert b1["audit_receipt"] is None


def test_06_hitl_approves_with_16char_sha256_receipt():
    ok = issue_hitl_receipt("REC-48", "ADVANCE", reviewer_id="hm_sarah_chen", token="ENT-APPROVE-1201")
    assert ok["status"] == "APPROVED_BY_HITL"
    assert len(ok["audit_receipt"]) == 16
