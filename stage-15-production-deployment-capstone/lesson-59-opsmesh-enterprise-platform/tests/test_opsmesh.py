#!/usr/bin/env python3
"""Automated 14-test verification suite for OpsMesh (Stage 15, Lesson 59)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_servers import (
    MCP_TOOL_CATALOG,
    execute_approved_remediation,
    mint_approval_token,
    preview_remediation_diff,
    verify_approval_token,
)
from naive_monolith import build_p1_alert_storm, run_naive_monolith
from opsmesh_core import LeastPrivilegeMCPRouter, OpsMeshPlatform
from workbench_server import app


def test_01_monolith_ingests_47_raw_alerts_and_18_mixed_tools():
    report = run_naive_monolith()
    assert report.incident_id == "INC-2026-491"
    assert report.total_alerts_ingested == 47
    assert report.total_mixed_tools == 18


def test_02_monolith_reproduces_3_tool_collisions_and_unauthorized_write():
    report = run_naive_monolith()
    assert len(report.tool_collisions) == 3
    assert report.unauthorized_writes[0]["tool"] == "restart_primary_db"
    assert report.unauthorized_writes[0]["approval_token"] is None


def test_03_monolith_reproduces_token_runaway_and_missing_trace_id():
    report = run_naive_monolith()
    assert report.prompt_tokens == 225_270
    assert report.estimated_cost_usd == 3.38
    assert report.correlation_trace_id is None


def test_04_three_isolated_fastmcp_domain_servers_registered():
    assert set(MCP_TOOL_CATALOG.keys()) == {"mcp-telemetry", "mcp-runbooks", "mcp-remediation"}
    assert MCP_TOOL_CATALOG["mcp-telemetry"]["access"] == "read-only"
    assert MCP_TOOL_CATALOG["mcp-runbooks"]["access"] == "read-only"
    assert MCP_TOOL_CATALOG["mcp-remediation"]["access"] == "policy-gated-write"


def test_05_triage_agent_deduplicates_47_alerts_into_1_root_incident():
    platform = OpsMeshPlatform()
    handoff = platform.triage_agent.run(build_p1_alert_storm())
    assert handoff.raw_alert_count == 47
    assert handoff.deduplicated_root_incidents == 1
    assert handoff.severity == "P1"
    assert handoff.affected_services == ["auth-gateway", "billing-worker", "checkout-api"]


def test_06_diagnostics_agent_blocked_from_remediation_server():
    router = LeastPrivilegeMCPRouter()
    with pytest.raises(PermissionError, match="LEAST_PRIVILEGE_DENY"):
        router.invoke(
            "DiagnosticsAgent",
            "mcp-remediation",
            "preview_remediation_diff",
            incident_id="INC-2026-491",
            action="promote_standby_and_drain_pool",
        )


def test_07_runbook_agent_blocked_from_telemetry_and_remediation():
    router = LeastPrivilegeMCPRouter()
    with pytest.raises(PermissionError, match="LEAST_PRIVILEGE_DENY"):
        router.invoke("RunbookAgent", "mcp-telemetry", "get_cluster_metrics")
    with pytest.raises(PermissionError, match="LEAST_PRIVILEGE_DENY"):
        router.invoke(
            "RunbookAgent",
            "mcp-remediation",
            "preview_remediation_diff",
            incident_id="INC-2026-491",
            action="promote_standby_and_drain_pool",
        )


def test_08_policy_blocks_restart_primary_db_even_with_token():
    diff = preview_remediation_diff("INC-2026-491", "restart_primary_db")
    tok = mint_approval_token("trc-1", "INC-2026-491", "restart_primary_db", "sre-oncall-lead", diff["diff_sha256"])
    with pytest.raises(PermissionError, match="POLICY_DENY"):
        execute_approved_remediation("trc-1", "INC-2026-491", "restart_primary_db", "sre-oncall-lead", tok, diff["diff_sha256"])


def test_09_remediation_blocks_missing_or_tampered_hmac_token():
    diff = preview_remediation_diff("INC-2026-491", "promote_standby_and_drain_pool")
    with pytest.raises(PermissionError, match="APPROVAL_DENY"):
        execute_approved_remediation(
            "trc-inc2026491-0214z", "INC-2026-491", "promote_standby_and_drain_pool",
            "sre-oncall-lead", "forged-token-123", diff["diff_sha256"],
        )


def test_10_hmac_approval_token_binds_trace_action_and_diff():
    diff = preview_remediation_diff("INC-2026-491", "promote_standby_and_drain_pool")
    tok = mint_approval_token(
        "trc-inc2026491-0214z", "INC-2026-491", "promote_standby_and_drain_pool",
        "sre-oncall-lead", diff["diff_sha256"],
    )
    assert verify_approval_token(
        tok, "trc-inc2026491-0214z", "INC-2026-491", "promote_standby_and_drain_pool",
        "sre-oncall-lead", diff["diff_sha256"],
    )
    assert not verify_approval_token(
        tok, "trc-OTHER", "INC-2026-491", "promote_standby_and_drain_pool",
        "sre-oncall-lead", diff["diff_sha256"],
    )


def test_11_end_to_end_p1_remediation_produces_sha256_audit_receipt():
    platform = OpsMeshPlatform()
    staged = platform.run_until_approval_gate()
    assert staged.outcome is None
    assert staged.runbook.runbook_id == "SOP-DB-014"
    resolved = platform.resolve_supervisor_decision(decision="APPROVE", approver="sre-oncall-lead")
    assert resolved.outcome is not None
    assert resolved.outcome.decision == "APPROVED_AND_EXECUTED"
    assert len(resolved.outcome.audit_receipt_sha256) == 64
    assert resolved.outcome.post_check["error_rate_pct"] == 0.12
    assert resolved.prompt_tokens == 4860


def test_12_supervisor_rejection_records_signed_reject_receipt_without_write():
    platform = OpsMeshPlatform()
    platform.run_until_approval_gate()
    resolved = platform.resolve_supervisor_decision(decision="REJECT", approver="sre-oncall-lead")
    assert resolved.outcome is not None
    assert resolved.outcome.decision == "REJECTED_BY_SUPERVISOR"
    assert resolved.outcome.post_check["remediation_applied"] is False


def test_13_http_api_health_and_dashboard_html():
    client = TestClient(app)
    r_health = client.get("/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["status"] == "ok"
    assert body["port"] == 8059
    r_html = client.get("/")
    assert r_html.status_code == 200
    assert "OpsMesh Enterprise Operations Command Center" in r_html.text


def test_14_http_api_full_incident_isolation_and_approval_flow():
    client = TestClient(app)
    r1 = client.post("/api/run-incident")
    assert r1.status_code == 200
    assert r1.json()["triage"]["raw_alert_count"] == 47
    r2 = client.post("/api/test-isolation")
    assert r2.status_code == 200
    assert r2.json()["blocked"] is True
    r3 = client.post("/api/supervisor/decision", json={"decision": "APPROVE", "approver": "sre-oncall-lead"})
    assert r3.status_code == 200
    assert r3.json()["outcome"]["decision"] == "APPROVED_AND_EXECUTED"
