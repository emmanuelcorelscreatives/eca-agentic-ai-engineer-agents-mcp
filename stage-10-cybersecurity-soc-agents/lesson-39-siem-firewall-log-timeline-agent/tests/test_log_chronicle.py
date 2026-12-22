"""Automated Pytest verification suite for LogChronicle SIEM & Firewall MCP Agent."""

from __future__ import annotations

import asyncio
from fastapi.testclient import TestClient
from naive_siem_triage import run_naive_triage
from mcp_siem_server import (
    correlate_firewall_flows,
    query_siem_alerts,
    reconstruct_incident_timeline,
    stage_containment_actions,
)
from log_chronicle_agent import run_investigation
from log_chronicle_workbench import app


def test_naive_triage_misses_correlated_chain():
    res = run_naive_triage()
    assert res["paged_ids"] == ["ALT-9001", "ALT-9002"]
    assert res["ignored_count"] == 4
    assert "ALT-9014" in res["ignored_ids"]


def test_query_siem_alerts_suppresses_authorized_scanner():
    res = query_siem_alerts("svc_backup_ops", exclude_authorized_scanners=True)
    assert res["matched_count"] == 4
    assert "ALT-9002" in res["suppressed_scanner_ids"]
    assert [a["alert_id"] for a in res["alerts"]] == ["ALT-9011", "ALT-9012", "ALT-9013", "ALT-9014"]


def test_correlate_firewall_flows_detects_exfiltration():
    res = correlate_firewall_flows("10.20.9.50", min_bytes_out_mb=0.2)
    assert res["matched_flow_count"] == 3
    assert res["total_egress_mb"] == 84.9
    assert "203.0.113.194" in res["suspicious_c2_ips"]


def test_reconstruct_incident_timeline_scores_97():
    res = reconstruct_incident_timeline("INC-2026-0839", "svc_backup_ops")
    assert res["risk_score"] == 97
    assert res["verdict"] == "CRITICAL_CONTAIN_NOW"
    assert res["correlated_hops"] == 4
    assert res["exfiltrated_https_mb"] == 84.6


def test_stage_containment_policy_gate():
    res = stage_containment_actions("INC-2026-0839", 97, "fin-db-01", "svc_backup_ops", "203.0.113.194")
    assert res["auto_executed_count"] == 2
    assert res["pending_approval_count"] == 2
    statuses = {a["action_id"]: a["status"] for a in res["actions"]}
    assert statuses["ACT-01"] == "AUTO_EXECUTED"
    assert statuses["ACT-02"] == "AUTO_EXECUTED"
    assert statuses["ACT-03"] == "PENDING_HUMAN_APPROVAL"
    assert statuses["ACT-04"] == "PENDING_HUMAN_APPROVAL"


def test_end_to_end_mcp_stdio_agent():
    report = asyncio.run(run_investigation(reset=True))
    assert len(report["mcp_tools_discovered"]) == 4
    assert report["timeline_analysis"]["risk_score"] == 97
    assert report["containment"]["pending_approval_count"] == 2


def test_workbench_dashboard_renders_incident():
    asyncio.run(run_investigation(reset=True))
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "LogChronicle" in resp.text
    assert "97/100" in resp.text
    assert "PENDING_HUMAN_APPROVAL" in resp.text


def test_workbench_human_approval_endpoint():
    asyncio.run(run_investigation(reset=True))
    client = TestClient(app)
    resp = client.post("/api/approvals/ACT-03?decision=APPROVE")
    assert resp.status_code == 200
    assert resp.json()["status"] == "APPROVED_BY_ANALYST"
    report = client.get("/api/report").json()
    assert report["containment"]["pending_approval_count"] == 1
