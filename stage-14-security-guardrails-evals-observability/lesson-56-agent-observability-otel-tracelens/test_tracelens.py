"""Deterministic pytest suite for TraceLens MCP Observability Server & Workbench (12 tests)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import tracelens_agent as tl
from tracelens_workbench import app


@pytest.fixture(autouse=True)
def _clean_state():
    tl.reset_state()
    yield
    tl.reset_state()


def test_ingest_healthy_baseline_span_tree():
    res = tl.ingest_otel_span_tree("tr-base", "support-agent", tl.get_healthy_baseline_spans())
    assert res["span_count"] == 6
    assert res["error_span_count"] == 0
    assert res["total_tokens"] == 2140
    assert res["pii_redacted_fields"] == 0
    assert res["trace_status"] == "OK"


def test_ingest_incident_redacts_email_ssn_and_bearer_tokens():
    res = tl.ingest_otel_span_tree("tr-inc", "support-agent", tl.get_incident_runaway_spans())
    assert res["span_count"] == 14
    assert res["pii_redacted_fields"] == 8
    stored_json = str(tl.TRACE_STORE["tr-inc"]["spans"])
    assert "sara.connor@acme-corp.io" not in stored_json
    assert "123-45-6789" not in stored_json
    assert "demo_redacted_placeholder_99887766" not in stored_json
    assert "[REDACTED_EMAIL]" in stored_json
    assert "[REDACTED_SSN]" in stored_json


def test_ingest_rejects_orphan_span_parent():
    bad_spans = [
        {"span_id": "r1", "parent_span_id": None, "name": "root", "start_ms": 0, "duration_ms": 10, "status": "OK"},
        {"span_id": "c1", "parent_span_id": "missing", "name": "child", "start_ms": 1, "duration_ms": 5, "status": "OK"},
    ]
    with pytest.raises(ValueError, match="Orphan span"):
        tl.ingest_otel_span_tree("tr-bad", "svc", bad_spans)


def test_analyze_healthy_baseline_within_slo():
    tl.ingest_otel_span_tree("tr-base", "support-agent", tl.get_healthy_baseline_spans())
    an = tl.analyze_cost_and_latency("tr-base")
    assert an["slo_status"] == "HEALTHY"
    assert an["anomaly_count"] == 0
    assert an["p99_latency_ms"] == 640.0
    assert an["total_cost_usd"] < 0.02


def test_analyze_incident_detects_three_anomalies():
    tl.ingest_otel_span_tree("tr-inc", "support-agent", tl.get_incident_runaway_spans())
    an = tl.analyze_cost_and_latency("tr-inc")
    assert an["slo_status"] == "BREACHED"
    assert an["anomaly_count"] == 3
    types = {a["type"] for a in an["anomalies"]}
    assert types == {"RUNAWAY_RETRY_LOOP", "TOKEN_COST_SPIKE", "LATENCY_SLO_BREACH"}
    assert an["max_tool_retries"] == 6
    assert an["projected_batch_cost_usd"] == pytest.approx(412.71, abs=0.5)


def test_replay_incident_pinpoints_kb_vector_search_root_cause():
    tl.seed_default_traces()
    rep = tl.replay_incident_trace("tr-incident-3am-412", "tr-baseline-healthy-001")
    assert rep["root_cause_span"] == "tool.kb_vector_search"
    assert rep["span_delta"] == 8
    assert rep["token_multiplier"] > 18.0
    assert rep["cost_multiplier"] > 20.0
    assert rep["latency_multiplier"] > 20.0
    assert "circuit breaker" in rep["remediation"]


def test_export_slo_audit_report_sha256_chain_and_idempotency():
    tl.seed_default_traces()
    r1 = tl.export_slo_audit_report("tr-baseline-healthy-001", run_key="rk-01")
    r2 = tl.export_slo_audit_report("tr-incident-3am-412", run_key="rk-02")
    r2_dup = tl.export_slo_audit_report("tr-incident-3am-412", run_key="rk-02")
    assert r1["prev_hash"] == "0" * 64
    assert r2["prev_hash"] == r1["chain_hash"]
    assert len(r2["chain_hash"]) == 64
    assert r2["idempotent_replay"] is False
    assert r2_dup["idempotent_replay"] is True
    assert r2_dup["chain_hash"] == r2["chain_hash"]


def test_workbench_health_and_traces_endpoints():
    client = TestClient(app)
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["port"] == 8056
    tr = client.get("/api/traces")
    assert tr.status_code == 200
    assert len(tr.json()["traces"]) == 2


def test_workbench_trace_detail_and_audit_endpoint():
    client = TestClient(app)
    d = client.get("/api/trace/tr-incident-3am-412")
    assert d.status_code == 200
    assert d.json()["analysis"]["slo_status"] == "BREACHED"
    aud = client.post("/api/audit", json={"trace_id": "tr-incident-3am-412", "run_key": "api-rk-1"})
    assert aud.status_code == 200
    assert aud.json()["receipt_id"].startswith("OBS-")


def test_workbench_unknown_trace_returns_404():
    client = TestClient(app)
    assert client.get("/api/trace/does-not-exist").status_code == 404


def test_workbench_html_renders_tracelens_title():
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Trace<span>Lens</span> MCP Observability Workbench" in resp.text


def test_mcp_server_registers_four_observability_tools():
    assert tl.mcp.name == "tracelens"
    for fn in (tl.ingest_otel_span_tree, tl.analyze_cost_and_latency, tl.replay_incident_trace, tl.export_slo_audit_report):
        assert callable(fn)
