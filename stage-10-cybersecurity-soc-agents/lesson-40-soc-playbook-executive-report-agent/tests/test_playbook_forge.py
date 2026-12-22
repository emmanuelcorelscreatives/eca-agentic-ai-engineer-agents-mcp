#!/usr/bin/env python3
"""Automated pytest suite for PlaybookForge (Lesson 40 — Stage 10 Finale)."""

import json
from fastapi.testclient import TestClient
from naive_report_gen import generate_naive_single_pass_draft
from mcp_playbook_server import (
    draft_soc_playbook_and_brief,
    evaluate_report_against_rubric,
    load_incident_evidence,
    stage_approved_incident_package,
)
from playbook_forge_agent import run_evaluator_optimizer
from playbook_forge_workbench import app


def test_naive_single_pass_fails_rubric():
    draft = generate_naive_single_pass_draft()
    res = json.loads(evaluate_report_against_rubric("INC-2026-8421", json.dumps(draft)))
    assert res["passed"] is False
    assert res["score"] < 40
    assert any("203.0.113.99" in d for d in res["defects"])


def test_evidence_loader_computes_deterministic_sha256():
    ev1 = json.loads(load_incident_evidence("INC-2026-8421"))
    ev2 = json.loads(load_incident_evidence("INC-2026-8421"))
    assert ev1["evidence_digest_sha256"] == ev2["evidence_digest_sha256"]
    assert len(ev1["evidence_items"]) == 5


def test_v1_draft_fails_with_58_and_concrete_defects():
    v1_str = draft_soc_playbook_and_brief("INC-2026-8421", iteration=1)
    ev = json.loads(evaluate_report_against_rubric("INC-2026-8421", v1_str))
    assert ev["passed"] is False
    assert ev["score"] == 58
    assert len(ev["defects"]) == 4


def test_stage_gate_blocks_unverified_v1_draft():
    v1_str = draft_soc_playbook_and_brief("INC-2026-8421", iteration=1)
    ev_str = evaluate_report_against_rubric("INC-2026-8421", v1_str)
    staged = json.loads(stage_approved_incident_package("INC-2026-8421", v1_str, ev_str))
    assert staged["staged"] is False
    assert "Refused to stage" in staged["reason"]


def test_evaluator_optimizer_converges_to_96_pass():
    state = run_evaluator_optimizer("INC-2026-8421", max_iterations=3)
    assert state["iterations_used"] == 2
    assert state["history"][0]["evaluation"]["score"] == 58
    assert state["history"][1]["evaluation"]["score"] == 96
    assert state["history"][1]["evaluation"]["passed"] is True
    assert state["staged"]["staged"] is True


def test_high_blast_radius_actions_require_human_approval():
    state = run_evaluator_optimizer("INC-2026-8421")
    steps = state["history"][-1]["draft"]["playbook_steps"]
    high_steps = [s for s in steps if s["blast_radius"] == "HIGH"]
    assert len(high_steps) == 2
    assert all(s["approval_state"] == "PENDING_HUMAN_APPROVAL" for s in high_steps)


def test_workbench_html_and_state_api():
    client = TestClient(app)
    r_html = client.get("/")
    assert r_html.status_code == 200
    assert "Playbook" in r_html.text and "INC-2026-8421" in r_html.text
    r_api = client.get("/api/state")
    assert r_api.status_code == 200
    assert r_api.json()["run"]["history"][-1]["evaluation"]["score"] == 96


def test_workbench_human_approval_decision_updates_audit():
    run_evaluator_optimizer("INC-2026-8421")
    client = TestClient(app)
    r = client.post(
        "/api/playbook/PB-03/decision",
        json={"decision": "APPROVED", "reviewer": "Emmanuel Corels (CISO)"},
    )
    assert r.status_code == 200
    assert r.json()["step"]["approval_state"] == "HUMAN_APPROVED"
    run_evaluator_optimizer("INC-2026-8421")
