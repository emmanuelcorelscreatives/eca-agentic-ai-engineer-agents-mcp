"""Automated 8-test pytest suite for MarketBrief (Stage 11 Finale, Lesson 44)."""
import json
import sqlite3
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from generate_research_dossier import generate_dossier
from naive_analyst import build_naive_memo
from mcp_marketbrief_server import (
    DB_PATH, ingest_financial_sources, cross_check_metrics_and_conflicts,
    synthesize_cited_research_brief, verify_citation_grounding_gate,
)
from marketbrief_workbench import app

@pytest.fixture(autouse=True)
def clean_state():
    if DB_PATH.exists():
        DB_PATH.unlink()
    generate_dossier()
    yield

def test_01_ingest_four_primary_exhibits_with_sha256():
    res = ingest_financial_sources()
    assert res["status"] == "OK"
    assert res["exhibit_count"] == 4
    assert [e["exhibit_id"] for e in res["exhibits"]] == ["EX-01", "EX-02", "EX-03", "EX-04"]
    assert all(len(e["sha256_prefix"]) == 16 for e in res["exhibits"])

def test_02_deterministic_decimal_reconciliation():
    ingest_financial_sources()
    rec = cross_check_metrics_and_conflicts()["reconciled_metrics"]
    assert Decimal(rec["q3_revenue_m"]) == Decimal("1428.50")
    assert Decimal(rec["yoy_revenue_growth_pct"]) == Decimal("21.40")
    assert Decimal(rec["consensus_revenue_beat_m"]) == Decimal("33.50")
    assert Decimal(rec["consensus_revenue_beat_pct"]) == Decimal("2.40")
    assert rec["gross_margin_yoy_bps"] == 190

def test_03_catches_stale_consensus_margin_conflict():
    ingest_financial_sources()
    res = cross_check_metrics_and_conflicts()
    assert res["conflict_count"] == 1
    cf = res["conflicts"][0]
    assert cf["conflict_id"] == "CONF-01" and cf["severity"] == "CRITICAL"
    assert cf["authoritative_value"] == "68.40%" and cf["conflicting_value"] == "71.20%"

def test_04_synthesized_brief_has_six_cited_claims():
    ingest_financial_sources()
    brief = synthesize_cited_research_brief()
    assert len(brief["claims"]) == 6
    assert all(c["citation_id"].startswith("EX-") for c in brief["claims"])

def test_05_citation_gate_blocks_naive_hallucinated_draft():
    ingest_financial_sources()
    gate = verify_citation_grounding_gate(json.dumps(build_naive_memo()))
    assert gate["verdict"] == "BLOCKED" and gate["score"] == 0 and gate["violation_count"] == 4

def test_06_citation_gate_approves_grounded_brief_100():
    ingest_financial_sources()
    brief = synthesize_cited_research_brief()
    gate = verify_citation_grounding_gate(json.dumps(brief))
    assert gate["verdict"] == "VERIFIED" and gate["score"] == 100 and gate["claims_verified"] == 6

def test_07_sqlite_audit_log_hash_chain_integrity():
    ingest_financial_sources()
    verify_citation_grounding_gate(json.dumps(synthesize_cited_research_brief()))
    conn = sqlite3.connect(str(DB_PATH))
    rows = conn.execute("SELECT prev_hash, entry_hash FROM audit_log ORDER BY id ASC").fetchall()
    conn.close()
    assert len(rows) >= 3 and rows[0][0] == "GENESIS_00000000"
    for i in range(1, len(rows)):
        assert rows[i][0] == rows[i - 1][1]

def test_08_fastapi_workbench_endpoints():
    client = TestClient(app)
    assert client.get("/api/state").status_code == 200
    r2 = client.post("/api/run")
    assert r2.status_code == 200
    body = r2.json()
    assert body["has_run"] is True and body["grounding_score"] == 100 and body["naive_score"] == 0
