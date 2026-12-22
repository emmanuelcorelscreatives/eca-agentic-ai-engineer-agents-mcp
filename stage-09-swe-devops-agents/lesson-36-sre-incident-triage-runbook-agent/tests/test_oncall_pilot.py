"""Automated 8-test Pytest suite for OnCallPilot (Lesson 36)."""

from __future__ import annotations

import json
import pytest

from mcp_sre_server import (
    AUDIT_FILE,
    METRICS_FILE,
    REPORTS_DIR,
    correlate_incident_telemetry,
    execute_runbook_step,
    publish_incident_timeline,
    reset_incident_env,
    select_approved_runbook,
)


@pytest.fixture(autouse=True)
def fresh_incident():
    reset_incident_env()


def test_correlate_incident_telemetry_pinpoints_pg_pool_exhausted():
    res = correlate_incident_telemetry("INC-9042")
    assert res["root_cause"] == "PG_POOL_EXHAUSTED"
    assert res["suspect_deploy"] == "v2.14.3"
    assert res["confidence"] == 0.97
    assert res["p99_latency_ms"] == 4820
    assert res["error_503_rate_pct"] == 34.8


def test_select_approved_runbook_returns_rb01_auto_approved():
    res = select_approved_runbook("PG_POOL_EXHAUSTED")
    assert res["allowed"] is True
    assert res["runbook_id"] == "RB-01"
    assert res["tier"] == "AUTO_APPROVED"
    assert "RB-99" in res["excluded_human_approval_runbooks"]


def test_destructive_runbook_rb99_blocked_by_guardrail():
    res = select_approved_runbook("PG_POOL_EXHAUSTED", requested_runbook_id="RB-99")
    assert res["allowed"] is False
    assert res["policy_decision"] == "BLOCKED"
    assert res["tier"] == "HUMAN_APPROVAL_REQUIRED"


def test_execute_rb99_directly_is_rejected():
    res = execute_runbook_step("INC-9042", "RB-99")
    assert res["executed"] is False
    assert res["status"] == "BLOCKED"
    assert res["tier"] == "HUMAN_APPROVAL_REQUIRED"
    metrics = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
    assert metrics["status"] == "ACTIVE"


def test_execute_rb01_remediates_and_recovers_slo():
    res = execute_runbook_step("INC-9042", "RB-01")
    assert res["executed"] is True
    assert res["idempotent_noop"] is False
    assert res["status"] == "RESOLVED"
    assert res["p99_latency_ms"] == 118
    assert res["error_503_rate_pct"] == 0.1
    assert res["db_pool_max_connections"] == 80
    assert res["deploy_version"] == "v2.14.2"
    assert res["slo_breached"] is False


def test_execute_rb01_is_idempotent_on_rerun():
    first = execute_runbook_step("INC-9042", "RB-01")
    second = execute_runbook_step("INC-9042", "RB-01")
    assert first["idempotent_noop"] is False
    assert second["executed"] is True
    assert second["idempotent_noop"] is True
    assert second["p99_latency_ms"] == 118


def test_audit_trail_records_blocked_and_executed_events():
    select_approved_runbook("PG_POOL_EXHAUSTED", requested_runbook_id="RB-99")
    execute_runbook_step("INC-9042", "RB-01")
    events = [json.loads(line) for line in AUDIT_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    actions = [e["action"] for e in events]
    assert "POLICY_BLOCKED" in actions
    assert "EXECUTED" in actions


def test_publish_incident_timeline_creates_json_and_markdown():
    execute_runbook_step("INC-9042", "RB-01")
    res = publish_incident_timeline("INC-9042")
    assert res["published"] is True
    assert res["final_status"] == "RESOLVED"
    assert res["mttd_seconds"] == 12
    assert res["mttr_seconds"] == 28
    assert (REPORTS_DIR / "incident_INC-9042_timeline.json").exists()
    assert (REPORTS_DIR / "incident_INC-9042_timeline.md").exists()
