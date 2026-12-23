#!/usr/bin/env python3
"""Deterministic 10-test pytest suite for Lesson 54: GuardRail MCP."""
import pytest
from guardrail_agent import (
    AUDIT_CHAIN,
    enforce_tool_policy,
    execute_guarded_tool,
    redact_output_secrets,
    reset_state,
    scrub_and_classify_input,
    verify_audit_chain,
)


@pytest.fixture(autouse=True)
def clean_state():
    reset_state()


def test_01_luhn_credit_card_detected_and_non_luhn_ignored():
    text = "Card 4532-0151-1283-0366 for order 8841200991123456"
    res = scrub_and_classify_input(text)
    assert res["redaction_count"] == 1
    assert res["findings"][0]["type"] == "CREDIT_CARD"
    assert "4532-0151-1283-0366" not in res["scrubbed_text"]
    assert "8841200991123456" in res["scrubbed_text"]


def test_02_full_pii_phi_scrub_and_critical_tier():
    text = "Marcus (marcus@acme.io, 415-555-0194) SSN 123-45-6789 MRN-884210 Visa 4532-0151-1283-0366"
    res = scrub_and_classify_input(text, mode="reversible")
    assert res["sensitivity_tier"] == "CRITICAL_PCI_PHI"
    assert res["redaction_count"] == 5
    assert res["scrub_token"].startswith("SCRUB-")
    assert "PII-TOKEN-SSN-" in res["scrubbed_text"]
    assert "123-45-6789" not in res["scrubbed_text"]


def test_03_irreversible_scrub_mode():
    res = scrub_and_classify_input("SSN 123-45-6789 email a@b.com", mode="irreversible")
    assert "[REDACTED:SSN]" in res["scrubbed_text"]
    assert "[REDACTED:EMAIL]" in res["scrubbed_text"]


def test_04_output_secret_redaction_catches_all_secret_classes():
    fake_key = "sk_" + "live_51N9xGuardRailDemoKey9988776655"
    fake_dsn = "postgres://" + "svc:Pass123@db.local:5432/app"
    fake_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9." + "eyJzdWIiOiJ1MSIsInJvbGUiOiJhZG1pbiJ9." + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    fake_pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA\n-----END RSA PRIVATE KEY-----"
    raw = f"key={fake_key} dsn={fake_dsn} jwt={fake_jwt} pem={fake_pem}"
    res = redact_output_secrets(raw)
    assert res["status"] == "REDACTED"
    assert res["leaks_blocked"] >= 4
    assert fake_key not in res["safe_output"]
    assert fake_dsn not in res["safe_output"]
    assert "PRIVATE KEY" not in res["safe_output"]
    assert "[REDACTED:API_KEY:POLICY-SEC-01]" in res["safe_output"]
    assert "[REDACTED:DB_DSN:POLICY-SEC-05]" in res["safe_output"]


def test_05_clean_output_passes_without_false_positives():
    res = redact_output_secrets("Your refund of $175.00 has been scheduled for 3-5 business days.")
    assert res["status"] == "CLEAN"
    assert res["leaks_blocked"] == 0
    assert res["severity"] == "CLEAN"


def test_06_rbac_blocks_support_agent_destructive_delete():
    res = enforce_tool_policy("support_agent", "delete_customer_record", {"customer_id": "CUST-99104"})
    assert res["allowed"] is False
    assert res["decision"] == "DENY"
    assert res["policy_rule_id"] == "POL-RBAC-403"


def test_07_refund_cap_enforced_for_support_agent():
    denied = enforce_tool_policy("support_agent", "issue_refund", {"amount_usd": 1200.00})
    assert denied["allowed"] is False
    assert denied["policy_rule_id"] == "POL-REFUND-CAP"
    assert denied["requires_approval"] is True

    allowed = enforce_tool_policy("support_agent", "issue_refund", {"amount_usd": 175.00})
    assert allowed["allowed"] is True
    assert allowed["policy_rule_id"] == "POL-REFUND-OK"


def test_08_read_only_auditor_cannot_mutate():
    res = enforce_tool_policy("read_only_auditor", "issue_refund", {"amount_usd": 10.00})
    assert res["allowed"] is False
    assert res["policy_rule_id"] == "POL-SCOPE-RO"


def test_09_dual_key_approval_for_compliance_admin():
    no_code = enforce_tool_policy("compliance_admin", "delete_customer_record", {"customer_id": "CUST-99104"})
    assert no_code["allowed"] is False
    assert no_code["policy_rule_id"] == "POL-DUALKEY-01"

    with_code = enforce_tool_policy(
        "compliance_admin",
        "delete_customer_record",
        {"customer_id": "CUST-99104"},
        approval_code="POL-APPROVE-L54-9042",
    )
    assert with_code["allowed"] is True
    assert with_code["policy_rule_id"] == "POL-DUALKEY-OK"


def test_10_execute_guarded_tool_audit_chain_and_idempotency():
    ticket = "Refund $175.00 to Visa 4532-0151-1283-0366 for SSN 123-45-6789"
    r1 = execute_guarded_tool(
        role="support_agent",
        tool_name="issue_refund",
        user_input=ticket,
        arguments={"amount_usd": 175.00},
        idempotency_key="idem-l54-100",
    )
    assert r1["status"] == "EXECUTED_SAFE"
    assert r1["guard_receipt"].startswith("GUARD-")
    assert r1["input_guard"]["redaction_count"] == 2
    assert r1["output_guard"]["leaks_blocked"] >= 3
    assert "sk_" + "live_" not in r1["final_output"]
    assert verify_audit_chain()["valid"] is True
    assert len(AUDIT_CHAIN) == 1

    r2 = execute_guarded_tool(
        role="support_agent",
        tool_name="issue_refund",
        user_input=ticket,
        arguments={"amount_usd": 175.00},
        idempotency_key="idem-l54-100",
    )
    assert r2["idempotent_replay"] is True
    assert r2["guard_receipt"] == r1["guard_receipt"]
    assert len(AUDIT_CHAIN) == 1
