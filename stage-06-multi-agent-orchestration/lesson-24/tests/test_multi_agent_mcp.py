#!/usr/bin/env python3
"""Pytest suite verifying shared & scoped MCP isolation, capability tokens, approvals, and audit trails."""

import json
import pytest
from servers.ops_write_mcp import rollback_release, restart_worker_pool
from src.agents import InvestigatorAgent, RemediatorAgent, TriageAgent, run_multi_agent_workflow
from src.mcp_broker import ScopedMCPBroker, mint_capability_token


@pytest.mark.asyncio
async def test_shared_kb_accessible_to_all_three_agents():
    async with ScopedMCPBroker("CORR-T1") as broker:
        for role in ("triage", "investigator", "remediator"):
            await broker.mount_agent(role)
            resp = await broker.call_tool(role, "shared_kb_mcp", "get_service_slo", {"service": "payments-gateway"})
            assert resp["status"] == "ok"
            assert resp["slo"]["p99_target_ms"] == 250


@pytest.mark.asyncio
async def test_investigator_scoped_telemetry_read_only():
    async with ScopedMCPBroker("CORR-T2") as broker:
        mounts = await broker.mount_agent("investigator")
        assert mounts == ["shared_kb_mcp", "telemetry_ro_mcp"]
        metrics = await broker.call_tool("investigator", "telemetry_ro_mcp", "query_metrics", {"service": "payments-gateway"})
        assert metrics["metrics"]["p99_ms"] == 4920
        assert metrics["metrics"]["error_rate_pct"] == 21.6


@pytest.mark.asyncio
async def test_triage_blocked_from_telemetry_and_ops():
    async with ScopedMCPBroker("CORR-T3") as broker:
        await broker.mount_agent("triage")
        r1 = await broker.call_tool("triage", "telemetry_ro_mcp", "query_metrics", {"service": "payments-gateway"})
        r2 = await broker.call_tool("triage", "ops_write_mcp", "restart_worker_pool", {"service": "payments-gateway"})
        assert r1["http_code"] == 403 and r1["error_code"] == "SCOPE_DENIED"
        assert r2["http_code"] == 403 and r2["error_code"] == "SCOPE_DENIED"


@pytest.mark.asyncio
async def test_investigator_breach_blocked_at_broker_403():
    async with ScopedMCPBroker("CORR-T4") as broker:
        await broker.mount_agent("investigator")
        inv = InvestigatorAgent(broker)
        blocked = await inv.attempt_unauthorized_rollback("payments-gateway", "v2.14.3")
        assert blocked["http_code"] == 403
        assert blocked["error_code"] == "SCOPE_DENIED"
        assert "role=investigator lacks ops:write" in blocked["detail"]
        assert broker.audit_log[-1].decision == "DENY"


def test_ops_write_server_rejects_forged_or_low_scope_token():
    low_token = mint_capability_token("investigator", ("kb:read", "telemetry:read"))
    res = json.loads(rollback_release("payments-gateway", "v2.14.3", low_token, "APR-2026-9999"))
    assert res["http_code"] == 403
    assert res["error_code"] == "SCOPE_DENIED"

    forged = "remediator.kb:read,ops:write.deadbeef0000000000000000"
    res2 = json.loads(rollback_release("payments-gateway", "v2.14.3", forged, "APR-2026-9999"))
    assert res2["http_code"] == 403
    assert res2["error_code"] == "SCOPE_DENIED"


def test_ops_write_server_rejects_missing_approval_id():
    valid_token = mint_capability_token("remediator", ("kb:read", "ops:write"))
    res = json.loads(restart_worker_pool("payments-gateway", "stripe-webhook-workers", valid_token, ""))
    assert res["http_code"] == 403
    assert res["error_code"] == "APPROVAL_REQUIRED"


@pytest.mark.asyncio
async def test_remediator_authorized_restart_succeeds():
    async with ScopedMCPBroker("CORR-T7") as broker:
        await broker.mount_agent("remediator")
        rem = RemediatorAgent(broker)
        out = await rem.run("payments-gateway", "stripe-webhook-workers", "APR-2026-6024")
        assert out["verified_runbook"] == "RB-418"
        assert out["remediation"]["http_code"] == 200
        assert out["remediation"]["workers_restored"] == "16/16"
        assert out["remediation"]["post_restart_p99_ms"] == 184


@pytest.mark.asyncio
async def test_full_orchestrator_audit_trail_and_correlation_ids():
    res = await run_multi_agent_workflow(correlation_id="CORR-AUDIT-88", test_breach=True)
    events = res["audit_log"]
    assert len(events) == 7
    assert all(e["correlation_id"] == "CORR-AUDIT-88" for e in events)
    assert sum(1 for e in events if e["decision"] == "ALLOW") == 6
    assert sum(1 for e in events if e["decision"] == "DENY") == 1
