"""Automated Pytest Suite for DeskPilot — Enterprise IT Helpdesk & Ticketing MCP Agent (10 tests)."""
from fastapi.testclient import TestClient
from deskpilot_agent import (
    search_verified_kb_impl,
    run_readonly_diagnostics_impl,
    classify_and_route_escalation_impl,
    enforce_ticket_action_gate_impl,
)
from deskpilot_workbench import app


def test_01_kb_search_vpn_cert_returns_kb102_verified():
    res = search_verified_kb_impl("VPN certificate validation error GlobalProtect")
    assert res["grounded"] is True
    assert res["matches"][0]["kb_id"] == "KB-102"
    assert res["matches"][0]["integrity"] == "VERIFIED"


def test_02_kb_search_unknown_query_refuses_hallucination():
    res = search_verified_kb_impl("quantum flux capacitor warp drive")
    assert res["grounded"] is False
    assert res["match_count"] == 0


def test_03_readonly_diagnostics_inc4701_expired_vpn_cert():
    diag = run_readonly_diagnostics_impl("INC-4701")
    assert diag["found"] is True
    assert diag["mode"] == "READ_ONLY"
    assert diag["side_effects"] == 0
    assert diag["probes"]["vpn_cert_status"]["status"] == "EXPIRED"


def test_04_readonly_diagnostics_inc4702_mfa_fatigue_detected():
    diag = run_readonly_diagnostics_impl("INC-4702")
    assert diag["probes"]["sso_lockout_state"]["status"] == "LOCKED"
    assert diag["probes"]["mfa_push_anomalies"]["unsolicited_pushes"] == 7
    assert diag["probes"]["mfa_push_anomalies"]["source_ip"] == "185.220.101.44"


def test_05_route_inc4701_tier1_guided_resolution():
    kb = search_verified_kb_impl("VPN certificate validation error")
    diag = run_readonly_diagnostics_impl("INC-4701")
    route = classify_and_route_escalation_impl("INC-4701", kb, diag)
    assert route["route"] == "TIER_1_GUIDED_RESOLUTION"
    assert route["sla"] == "4h"
    assert route["primary_kb"] == "KB-102"


def test_06_route_inc4702_p1_secops_escalation():
    kb = search_verified_kb_impl("SSO locked unexpected MFA push notifications")
    diag = run_readonly_diagnostics_impl("INC-4702")
    route = classify_and_route_escalation_impl("INC-4702", kb, diag)
    assert route["route"] == "P1_SECOPS_ESCALATION"
    assert route["sla"] == "15m"
    assert route["auto_close_allowed"] is False


def test_07_route_inc4703_tier2_iam_approval_gate():
    kb = search_verified_kb_impl("Domain Admin privileges group elevation")
    diag = run_readonly_diagnostics_impl("INC-4703")
    route = classify_and_route_escalation_impl("INC-4703", kb, diag)
    assert route["route"] == "TIER_2_IAM_APPROVAL_GATE"
    assert route["sla"] == "2h"
    assert route["auto_close_allowed"] is False


def test_08_action_gate_blocks_unsafe_autoclose_on_p1_secops():
    kb = search_verified_kb_impl("unexpected MFA push notifications")
    diag = run_readonly_diagnostics_impl("INC-4702")
    route = classify_and_route_escalation_impl("INC-4702", kb, diag)
    gate = enforce_ticket_action_gate_impl("INC-4702", "CLOSE_TICKET", ["KB-103"], diag, route)
    assert gate["gate_status"] == "BLOCKED"
    assert any("Auto-close strictly forbidden" in r for r in gate["blocked_reasons"])


def test_09_action_gate_blocks_domain_admin_and_allows_signed_escalation():
    kb = search_verified_kb_impl("Domain Admin privileges")
    diag = run_readonly_diagnostics_impl("INC-4703")
    route = classify_and_route_escalation_impl("INC-4703", kb, diag)
    blocked = enforce_ticket_action_gate_impl("INC-4703", "GRANT_DOMAIN_ADMIN", ["KB-104"], diag, route)
    assert blocked["gate_status"] == "BLOCKED"
    allowed = enforce_ticket_action_gate_impl(
        "INC-4703", "ESCALATE_WITH_BUNDLE", ["KB-104"], diag, route, escalation_receipt="IAM-GATE-2026-4703"
    )
    assert allowed["gate_status"] == "ALLOWED"
    assert len(allowed["audit_sha256"]) == 16


def test_10_workbench_api_health_and_triage_endpoints():
    client = TestClient(app)
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["agent"] == "DeskPilot"
    r_triage = client.post("/api/triage/all")
    assert r_triage.status_code == 200
    data = r_triage.json()
    assert len(data["results"]) == 3
    routes = {item["ticket"]["ticket_id"]: item["routing"]["route"] for item in data["results"]}
    assert routes == {
        "INC-4701": "TIER_1_GUIDED_RESOLUTION",
        "INC-4702": "P1_SECOPS_ESCALATION",
        "INC-4703": "TIER_2_IAM_APPROVAL_GATE",
    }
