"""Comprehensive Unit & Async Tests for Lesson 21 Multi-Agent Patterns."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from src.router_pattern import route_request
from src.fanout_pattern import benchmark_fanout
from src.orchestrator_worker import decompose_goal, run_orchestrator_worker
from src.evaluator_optimizer import run_evaluator_optimizer
from ui.patterns_studio import app


def test_router_classifies_security_billing_devops():
    sec = route_request("Urgent: leaked API token triggered unauthorized firewall alert")
    assert sec.route == "security"
    assert sec.escalated is False
    assert sec.confidence >= 0.90
    assert sec.specialist_agent == "SecurityIncidentAgent"

    bill = route_request("Customer was overbilled on invoice #8821 and needs a prorated refund")
    assert bill.route == "billing"
    assert bill.escalated is False
    assert bill.specialist_agent == "BillingOperationsAgent"

    ops = route_request("Production Kubernetes pod is in CrashLoopBackOff after deploy")
    assert ops.route == "devops"
    assert ops.escalated is False
    assert ops.specialist_agent == "DevOpsReliabilityAgent"


def test_router_low_confidence_fallback_escalation():
    res = route_request("Can you help me brainstorm team offsite themes for next quarter?")
    assert res.route == "general"
    assert res.escalated is True
    assert res.confidence < 0.60
    assert res.specialist_agent == "GeneralTriageAgent"


async def test_parallel_fanout_beats_sequential_latency():
    bench = await benchmark_fanout("payments-api v2.4 PR #418")
    assert len(bench.findings) == 3
    assert bench.parallel_ms < bench.sequential_ms
    assert bench.speedup >= 2.0
    agents = {f.agent for f in bench.findings}
    assert agents == {"SecurityAuditor", "PerformanceProfiler", "ComplianceChecker"}


async def test_orchestrator_worker_dynamic_decomposition_and_synthesis():
    subtasks = decompose_goal("Ship a Zero-Downtime API Migration Plan")
    assert len(subtasks) == 4

    run = await run_orchestrator_worker("Ship a Zero-Downtime API Migration Plan")
    assert run.subtask_count == 4
    assert len(run.worker_results) == 4
    assert "SchemaWorker" in run.synthesized_plan
    assert "RollbackWorker" in run.synthesized_plan


def test_evaluator_optimizer_score_climbs_and_passes():
    run = run_evaluator_optimizer("INC-2026-418", threshold=0.90, max_iterations=3)
    assert run.passed is True
    assert run.stopped_by_cap is False
    assert len(run.iterations) == 3
    scores = [it.rubric.overall for it in run.iterations]
    assert scores[0] < scores[1] < scores[2]
    assert run.final_score >= 0.90


def test_evaluator_optimizer_respects_max_iterations_safety_cap():
    run = run_evaluator_optimizer("INC-2026-418", threshold=0.90, max_iterations=1)
    assert run.passed is False
    assert run.stopped_by_cap is True
    assert len(run.iterations) == 1
    assert run.final_score < 0.90


async def test_patterns_studio_fastapi_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        home = await client.get("/")
        assert home.status_code == 200
        assert "Multi-Agent" in home.text

        r = await client.post("/api/router", json={"query": "leaked token firewall alert"})
        assert r.status_code == 200
        assert r.json()["route"] == "security"

        f = await client.post("/api/fanout", json={"artifact": "checkout-svc"})
        assert f.status_code == 200
        assert f.json()["speedup"] >= 2.0

        o = await client.post("/api/orchestrator", json={"goal": "Ship a Zero-Downtime API Migration Plan"})
        assert o.status_code == 200
        assert o.json()["subtask_count"] == 4

        e = await client.post("/api/evaluator", json={"incident_id": "INC-2026-418", "max_iterations": 3})
        assert e.status_code == 200
        assert e.json()["passed"] is True
