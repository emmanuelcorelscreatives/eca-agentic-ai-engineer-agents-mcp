"""Pytest suite for Lesson 27: CrewAI Role-Based Multi-Agent Pipelines."""

from __future__ import annotations

import json
import threading
import time

import pytest
import uvicorn
from fastapi.testclient import TestClient
from pydantic import ValidationError

from crew_pipeline import (
    GoNoGoBrief,
    ReleaseFindings,
    SecurityPolicyAuditTool,
    SecurityVerdict,
    ServiceTelemetryTool,
    run_release_crew,
)
from local_crew_gateway import app


@pytest.fixture(scope="module")
def live_gateway_url():
    port = 18027
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    time.sleep(0.8)
    yield f"http://127.0.0.1:{port}/v1"
    server.should_exit = True
    thread.join(timeout=3)


def test_custom_telemetry_tool():
    tool = ServiceTelemetryTool()
    raw = tool._run(release_id="REL-2026-042")
    data = json.loads(raw)
    assert data["service_name"] == "checkout-api"
    assert data["error_rate_pct"] == 0.18
    assert data["p99_latency_ms"] == 142


def test_custom_security_tool():
    tool = SecurityPolicyAuditTool()
    raw = tool._run(release_id="REL-2026-043")
    data = json.loads(raw)
    assert data["critical_cves"] == 2
    assert data["policy_passed"] is False
    assert data["risk_level"] == "CRITICAL"


def test_pydantic_schema_rejects_invalid_values():
    with pytest.raises(ValidationError):
        ReleaseFindings(
            release_id="REL-2026-042",
            service_name="checkout-api",
            error_rate_pct=150.0,
            p99_latency_ms=120,
            telemetry_status="HEALTHY",
        )
    with pytest.raises(ValidationError):
        GoNoGoBrief(
            release_id="REL-2026-042",
            decision="MAYBE",
            confidence_score=0.5,
            executive_summary="Unclear",
        )


def test_sequential_pipeline_go_release(live_gateway_url):
    res = run_release_crew("REL-2026-042", process_mode="sequential", base_url=live_gateway_url)
    assert res["process_mode"] == "sequential"
    assert res["task_count"] == 3
    assert all(t["validated"] for t in res["tasks"])
    assert res["tasks"][0]["pydantic"]["service_name"] == "checkout-api"
    assert res["tasks"][1]["pydantic"]["policy_passed"] is True
    assert res["final_brief"]["decision"] == "GO"
    assert res["final_brief"]["confidence_score"] == 0.94


def test_sequential_pipeline_nogo_release(live_gateway_url):
    res = run_release_crew("REL-2026-043", process_mode="sequential", base_url=live_gateway_url)
    assert all(t["validated"] for t in res["tasks"])
    assert res["tasks"][0]["pydantic"]["telemetry_status"] == "DEGRADED"
    assert res["tasks"][1]["pydantic"]["critical_cves"] == 2
    assert res["final_brief"]["decision"] == "NO-GO"


def test_hierarchical_pipeline_delegation(live_gateway_url):
    res = run_release_crew("REL-2026-042", process_mode="hierarchical", base_url=live_gateway_url)
    assert res["process_mode"] == "hierarchical"
    assert all(t["validated"] for t in res["tasks"])
    assert res["final_brief"]["decision"] == "GO"


def test_dashboard_state_endpoint():
    client = TestClient(app)
    resp = client.get("/api/state")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["roster"]) == 3
    assert "REL-2026-042" in body["releases"]


def test_dashboard_html_renders():
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "CrewAI Mission Control" in resp.text
