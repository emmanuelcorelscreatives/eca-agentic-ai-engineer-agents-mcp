"""Deterministic 8-test Pytest suite for ThreatPulse (Lesson 37)."""

import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient

from mcp_threat_intel_server import (
    correlate_threat_campaign,
    enrich_ioc_multifeed,
    normalize_and_extract_iocs,
    refang_indicator,
    reset_soc_env,
    stage_soc_response,
)
from soc_triage_workbench import app
from threat_pulse_agent import run_triage

REPORTS_DIR = Path(__file__).resolve().parent.parent / "soc_env" / "reports"


def test_01_reset_and_refang_obfuscated_domain():
    res = reset_soc_env()
    assert res["batch_id"] == "BATCH-407"
    assert res["raw_alert_count"] == 4
    assert refang_indicator("hxxps://login-microsoft-sec[.]support/auth") == "login-microsoft-sec.support"


def test_02_normalize_extracts_all_four_iocs():
    reset_soc_env()
    norm = normalize_and_extract_iocs("BATCH-407")
    assert norm["count"] == 4
    types = {item["indicator"]: item["ioc_type"] for item in norm["iocs"]}
    assert types["151.101.1.69"] == "ip"
    assert types["login-microsoft-sec.support"] == "domain"
    assert types["185.220.101.44"] == "ip"
    assert types["9b74c9897bac770ffc029102a200c5de"] == "hash"


def test_03_allowlisted_cdn_suppressed_as_false_positive():
    reset_soc_env()
    enr = enrich_ioc_multifeed("151.101.1.69", "ip")
    assert enr["allowlisted"] is True
    assert enr["cdn_provider"] == "Fastly Global CDN"
    assert enr["risk_score"] <= 10
    assert enr["verdict"] == "SUPPRESS_FALSE_POSITIVE"


def test_04_obfuscated_phishing_domain_caught_as_critical():
    reset_soc_env()
    enr = enrich_ioc_multifeed("hxxps://login-microsoft-sec[.]support/auth", "domain")
    assert enr["indicator"] == "login-microsoft-sec.support"
    assert enr["risk_score"] >= 70
    assert enr["verdict"] == "CRITICAL_CONTAIN_AND_ESCALATE"
    assert "T1566.002" in enr["mitre_attack"]


def test_05_campaign_correlation_links_three_shadowdrop_iocs():
    reset_soc_env()
    norm = normalize_and_extract_iocs("BATCH-407")
    enriched = [enrich_ioc_multifeed(i["indicator"], i["ioc_type"]) for i in norm["iocs"]]
    corr = correlate_threat_campaign(json.dumps(enriched))
    assert corr["critical_count"] == 3
    assert corr["suppressed_false_positives"] == ["151.101.1.69"]
    assert len(corr["campaigns"]) == 1
    assert corr["campaigns"][0]["campaign_id"] == "CMP-2026-SHADOWDROP"
    assert len(corr["campaigns"][0]["indicators"]) == 3


def test_06_firewall_blocks_require_human_approval_while_edr_auto_runs():
    reset_soc_env()
    norm = normalize_and_extract_iocs("BATCH-407")
    enriched = [enrich_ioc_multifeed(i["indicator"], i["ioc_type"]) for i in norm["iocs"]]
    corr = correlate_threat_campaign(json.dumps(enriched))
    resp = stage_soc_response("BATCH-407", json.dumps(enriched), json.dumps(corr))
    by_action = [(a["action"], a["status"]) for a in resp["response_actions"]]
    assert ("EDR_QUARANTINE_HOST", "AUTO_EXECUTED") in by_action
    assert by_action.count(("EDGE_FIREWALL_BLOCK", "PENDING_HUMAN_APPROVAL")) == 2
    assert ("SUPPRESS_ALERT", "AUTO_EXECUTED") in by_action


def test_07_end_to_end_agent_over_mcp_stdio():
    res = asyncio.run(run_triage(batch_id="BATCH-407", do_reset=True))
    assert res["metrics"]["total_iocs"] == 4
    assert res["metrics"]["critical_escalated"] == 3
    assert res["metrics"]["false_positives_suppressed"] == 1
    assert (REPORTS_DIR / "triage_BATCH-407_report.json").exists()
    assert (REPORTS_DIR / "triage_BATCH-407_report.md").exists()
    assert (REPORTS_DIR / "audit_trail.jsonl").exists()


def test_08_fastapi_soc_workbench_renders_report_and_audit():
    client = TestClient(app)
    r_html = client.get("/")
    assert r_html.status_code == 200
    assert "CMP-2026-SHADOWDROP" in r_html.text
    assert "PENDING HUMAN APPROVAL" in r_html.text
    r_api = client.get("/api/report")
    assert r_api.status_code == 200
    assert r_api.json()["metrics"]["critical_escalated"] == 3
