"""Deterministic 8-test Pytest suite for PhishLens (Stage 10, Lesson 38)."""

import asyncio
from fastapi.testclient import TestClient

import mcp_phishing_server as srv
from phish_lens_agent import run_phish_lens
from phish_lens_workbench import app


def test_01_reset_phish_env():
    res = srv.reset_phish_env()
    assert res["status"] == "reset_ok"
    assert res["batch_id"] == "MAIL-BATCH-308"
    assert res["email_count"] == 3


def test_02_parse_headers_legitimate_vs_spoofed():
    srv.reset_phish_env()
    clean = srv.parse_email_headers("EML-308-A")
    spoof = srv.parse_email_headers("EML-308-B")
    assert clean["aligned"] is True
    assert clean["header_risk_score"] == 0
    assert spoof["aligned"] is False
    assert spoof["dmarc"] == "fail"
    assert spoof["header_risk_score"] >= 85


def test_03_inspect_urls_refangs_punycode_and_redirects():
    srv.reset_phish_env()
    u_phish = srv.inspect_suspicious_urls("EML-308-B")
    u_redir = srv.inspect_suspicious_urls("EML-308-C")
    assert u_phish["url_risk_score"] >= 90
    assert "PUNYCODE_HOMOGLYPH_DOMAIN" in u_phish["urls"][0]["flags"]
    assert u_phish["urls"][0]["final_domain"] == "credential-drop.top"
    assert u_redir["urls"][0]["redirect_hops"] == 2


def test_04_analyze_attachment_macro_and_clean_pdf():
    srv.reset_phish_env()
    p_clean = srv.analyze_attachment_payload("EML-308-A")
    p_macro = srv.analyze_attachment_payload("EML-308-B")
    assert p_clean["payload_risk_score"] <= 10
    assert p_macro["payload_risk_score"] >= 90
    assert "DOUBLE_EXTENSION_MASQUERADE" in p_macro["attachments"][0]["flags"]
    assert "MACRO_ENABLED_OFFICE_PAYLOAD" in p_macro["attachments"][0]["flags"]


def test_05_stage_disposition_policy_gates():
    srv.reset_phish_env()
    rel = srv.stage_phishing_disposition("EML-308-A", 0, 4, 5, ["ALLOWLISTED_VENDOR_DOMAIN"])
    quar = srv.stage_phishing_disposition("EML-308-B", 90, 100, 100, ["DMARC_FAIL", "MALICIOUS_HASH"])
    hold = srv.stage_phishing_disposition("EML-308-C", 14, 70, 0, ["SUSPICIOUS_SHORTENER_REDIRECT"])
    assert rel["disposition"] == "AUTO_RELEASED"
    assert quar["disposition"] == "AUTO_QUARANTINED"
    assert any(a["status"] == "PENDING_HUMAN_APPROVAL" for a in quar["staged_actions"])
    assert hold["disposition"] == "HOLD_FOR_ANALYST_REVIEW"


def test_06_full_mcp_stdio_agent_run():
    rep = asyncio.run(run_phish_lens(reset=True))
    assert rep["summary"]["total_emails"] == 3
    assert rep["summary"]["auto_released"] == 1
    assert rep["summary"]["auto_quarantined"] == 1
    assert rep["summary"]["held_for_review"] == 1
    assert rep["summary"]["pending_human_approval"] == 2


def test_07_workbench_html_and_api_report():
    asyncio.run(run_phish_lens(reset=True))
    client = TestClient(app)
    r_html = client.get("/")
    assert r_html.status_code == 200
    assert "PhishLens" in r_html.text
    assert "PENDING_HUMAN_APPROVAL" in r_html.text
    r_api = client.get("/api/report")
    assert r_api.status_code == 200
    assert r_api.json()["summary"]["auto_quarantined"] == 1


def test_08_mcp_tool_audit_trail_recorded():
    asyncio.run(run_phish_lens(reset=True))
    client = TestClient(app)
    r_audit = client.get("/api/audit")
    assert r_audit.status_code == 200
    entries = r_audit.json()["entries"]
    assert len(entries) == 12
    tools_seen = {e["tool"] for e in entries}
    assert tools_seen == {
        "parse_email_headers",
        "inspect_suspicious_urls",
        "analyze_attachment_payload",
        "stage_phishing_disposition",
    }
