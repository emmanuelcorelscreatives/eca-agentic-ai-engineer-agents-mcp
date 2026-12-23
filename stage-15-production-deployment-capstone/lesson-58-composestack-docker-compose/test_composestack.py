#!/usr/bin/env python3
"""12-test pytest verification suite for ComposeStack (Stage 15, Lesson 58)."""
from pathlib import Path
from fastapi.testclient import TestClient

from composestack_core import ComposeStackRuntime, ComposeTopologyValidator
from composestack_mcp import (
    validate_compose_topology,
    dispatch_async_job,
    query_vector_index,
    export_stack_health_receipt,
)
from composestack_workbench import app

LAB_DIR = Path(__file__).resolve().parent


def test_01_five_service_compose_topology_passes_all_gates():
    res = ComposeTopologyValidator(LAB_DIR).validate()
    assert res["service_count"] == 5
    assert res["passed_gates"] == 6
    assert res["all_passed"] is True


def test_02_non_root_and_readonly_rootfs_enforced():
    data = ComposeTopologyValidator(LAB_DIR).parse_compose()
    for name, cfg in data["services"].items():
        assert str(cfg["user"]) not in ("0", "0:0", "root")
        assert cfg["read_only"] is True


def test_03_network_isolation_agent_net_internal_only_api_on_edge():
    data = ComposeTopologyValidator(LAB_DIR).parse_compose()
    assert data["networks"]["agent-net"]["internal"] is True
    for name, cfg in data["services"].items():
        if name == "agent-api":
            assert "edge-net" in cfg["networks"]
            assert any("8058" in p for p in cfg["ports"])
        else:
            assert "edge-net" not in cfg["networks"]
            assert "ports" not in cfg


def test_04_zero_hardcoded_secrets_across_compose_and_dockerfiles():
    res = ComposeTopologyValidator(LAB_DIR).validate()
    sec_gate = next(g for g in res["gates"] if g["gate"] == "zero_hardcoded_secrets")
    assert sec_gate["passed"] is True


def test_05_kahn_topological_boot_waves_order():
    res = ComposeTopologyValidator(LAB_DIR).validate()
    assert res["boot_waves"] == [
        ["vector-db"],
        ["mcp-ops", "mcp-search"],
        ["worker-queue"],
        ["agent-api"],
    ]


def test_06_stack_boot_marks_all_five_services_healthy():
    rt = ComposeStackRuntime(LAB_DIR)
    boot = rt.boot_stack()
    assert boot["stack_status"] == "ALL_HEALTHY"
    assert boot["healthy_services"] == 5
    assert boot["boot_log"][0]["service"] == "vector-db"
    assert boot["boot_log"][-1]["service"] == "agent-api"


def test_07_vector_db_cosine_retrieval_ranks_relevant_runbook_first():
    rt = ComposeStackRuntime(LAB_DIR)
    hits = rt.vector_db.query("service_healthy vector-db ConnectionRefusedError HNSW", top_k=3)
    assert len(hits) == 3
    assert hits[0]["id"] == "doc-01"
    assert hits[0]["score"] > 0.35


def test_08_worker_queue_recovers_from_transient_failure_within_retries():
    rt = ComposeStackRuntime(LAB_DIR)
    job = rt.worker_queue.dispatch("job-retry-ok", "embed_runbooks", {"doc_count": 16, "simulate_failures": 2})
    assert job["status"] == "COMPLETED"
    assert job["attempts"] == 3
    assert job["dispatch_ms"] < 50.0


def test_09_worker_queue_isolates_poison_pill_into_dead_letter_queue():
    rt = ComposeStackRuntime(LAB_DIR)
    job = rt.worker_queue.dispatch("job-dlq-01", "corrupt_ingest", {"doc_count": 1, "simulate_failures": 5})
    assert job["status"] == "DEAD_LETTER"
    assert job["attempts"] == 3
    assert "job-dlq-01" in rt.worker_queue.dead_letter


def test_10_health_receipt_sha256_detects_tampering():
    rt = ComposeStackRuntime(LAB_DIR)
    rt.boot_stack()
    rec = rt.export_health_receipt()
    assert rt.verify_health_receipt(rec) is True
    rec["payload"]["healthy_services"] = 4
    assert rt.verify_health_receipt(rec) is False


def test_11_fastmcp_four_tools_contract():
    v = validate_compose_topology()
    assert v["all_passed"] is True
    q = query_vector_index("network isolation edge-net agent-net", top_k=2)
    assert q["hits"][0]["id"] == "doc-02"
    j = dispatch_async_job("job-mcp-test", "sync_docs", doc_count=10, simulate_failures=0)
    assert j["status"] == "COMPLETED"
    r = export_stack_health_receipt()
    assert r["verified"] is True and len(r["sha256"]) == 64


def test_12_fastapi_workbench_endpoints_on_port_8058():
    client = TestClient(app)
    assert client.get("/").status_code == 200
    assert client.get("/api/health").json()["port"] == 8058
    boot = client.post("/api/boot").json()
    assert boot["healthy_services"] == 5
    rec = client.post("/api/receipt").json()
    assert rec["verified"] is True
