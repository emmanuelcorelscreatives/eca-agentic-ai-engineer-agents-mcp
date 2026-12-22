"""Pytest suite verifying 4-stack schema parity, benchmark metrics, and Decision Advisor."""

from __future__ import annotations

import threading
import time

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from decision_matrix import AdvisorRequest, SCENARIO_PRESETS, recommend_framework
from local_bench_gateway import app
from run_benchmark import run_full_benchmark
from schemas import TriageDecision
from stacks import agents_sdk_stack, crewai_stack, langgraph_stack, pure_python_stack

TEST_PORT = 8128
TEST_BASE_URL = f"http://127.0.0.1:{TEST_PORT}/v1"


@pytest.fixture(scope="module")
def live_gateway():
    config = uvicorn.Config(app, host="127.0.0.1", port=TEST_PORT, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(40):
        try:
            if httpx.get(f"http://127.0.0.1:{TEST_PORT}/health", timeout=1.0).status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    yield TEST_BASE_URL
    server.should_exit = True
    thread.join(timeout=5)


def test_all_four_stacks_return_identical_validated_schema(live_gateway):
    d_py = pure_python_stack.run_triage("INC-4028", base_url=live_gateway)
    d_lg = langgraph_stack.run_triage("INC-4028", base_url=live_gateway)
    d_oa = agents_sdk_stack.run_triage("INC-4028", base_url=live_gateway)
    d_cr = crewai_stack.run_triage("INC-4028", base_url=live_gateway)

    for dec in (d_py, d_lg, d_oa, d_cr):
        assert isinstance(dec, TriageDecision)
        assert dec.incident_id == "INC-4028"
        assert dec.refund_approved is True
        assert dec.refund_amount_usd == 149.0

    assert d_py.model_dump() == d_lg.model_dump() == d_oa.model_dump() == d_cr.model_dump()


def test_policy_guardrail_holds_over_cap_refund(live_gateway):
    dec = pure_python_stack.run_triage("INC-4035", base_url=live_gateway)
    assert dec.customer_tier == "Starter"
    assert dec.policy_check_passed is False
    assert dec.refund_approved is False
    assert dec.refund_amount_usd == 0.0
    assert "Finance review" in dec.recommended_action


def test_benchmark_harness_measures_all_four_stacks(live_gateway, tmp_path):
    report = run_full_benchmark(
        runs=2,
        incident_id="INC-4028",
        base_url=live_gateway,
        save_path=tmp_path / "bench.json",
    )
    assert report["output_parity"] is True
    assert len(report["results"]) == 4
    by_key = {r["key"]: r for r in report["results"]}
    for r in report["results"]:
        assert r["cold_start_ms"] > 0
        assert r["overhead_ms"] > 0
        assert r["peak_mem_mb"] > 0
        assert r["loc"] > 0
        assert r["schema_passes"] == 2
    assert by_key["pure_python"]["cold_start_ms"] < by_key["crewai"]["cold_start_ms"]


def test_advisor_recommends_pure_python_for_low_latency():
    res = recommend_framework(AdvisorRequest(**SCENARIO_PRESETS["ultra_low_latency"]["weights"]))
    assert res["winner"]["key"] == "pure_python"


def test_advisor_recommends_langgraph_for_stateful_hitl():
    res = recommend_framework(AdvisorRequest(**SCENARIO_PRESETS["stateful_hitl_graph"]["weights"]))
    assert res["winner"]["key"] == "langgraph"


def test_advisor_recommends_agents_sdk_for_mcp_handoffs():
    res = recommend_framework(AdvisorRequest(**SCENARIO_PRESETS["fast_mcp_handoffs"]["weights"]))
    assert res["winner"]["key"] == "openai_agents_sdk"


def test_advisor_recommends_crewai_for_role_based_ops_crew():
    res = recommend_framework(AdvisorRequest(**SCENARIO_PRESETS["role_based_ops_crew"]["weights"]))
    assert res["winner"]["key"] == "crewai"


def test_studio_api_endpoints_return_valid_payloads():
    client = TestClient(app)
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_advise = client.post("/api/advise", json=SCENARIO_PRESETS["stateful_hitl_graph"]["weights"])
    assert r_advise.status_code == 200
    assert r_advise.json()["winner"]["key"] == "langgraph"
