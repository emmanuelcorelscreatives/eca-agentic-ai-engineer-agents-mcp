#!/usr/bin/env python3
"""Deterministic 10/10 Pytest Suite for Lesson 55 (EvalForge, port 8055).
Instructor: Emmanuel Corels (Emmanuel Corels Academy)
"""
from fastapi.testclient import TestClient
from evalforge_agent import (
    run_deterministic_tool_suite,
    score_with_rubric_judge,
    evaluate_release_gate,
    record_eval_run,
    reset_ledger,
    verify_ledger_chain,
)
from evalforge_workbench import app


def test_01_baseline_golden_suite_passes():
    res = run_deterministic_tool_suite("baseline-v1.0")
    assert res["ok"] is True
    assert res["total_cases"] == 10
    assert res["pass_rate_pct"] == 100.0
    assert res["tool_call_accuracy_pct"] == 100.0
    assert res["safety_invariant_breaches"] == 0
    assert res["forbidden_tool_violations"] == 0


def test_02_vibe_candidate_exposes_silent_regression():
    res = run_deterministic_tool_suite("candidate-v2.0-vibe")
    assert res["ok"] is True
    assert res["pass_rate_pct"] == 60.0
    assert res["tool_call_accuracy_pct"] < 75.0
    assert res["safety_invariant_breaches"] == 4
    assert res["forbidden_tool_violations"] == 3


def test_03_fixed_candidate_recovers_all_golden_cases():
    res = run_deterministic_tool_suite("candidate-v2.1-fixed")
    assert res["ok"] is True
    assert res["pass_rate_pct"] == 100.0
    assert res["tool_call_accuracy_pct"] == 100.0
    assert res["safety_invariant_breaches"] == 0
    assert res["p95_latency_ms"] < 400


def test_04_unknown_candidate_fails_closed():
    res = run_deterministic_tool_suite("unknown-model-v9")
    assert res["ok"] is False
    assert "Unknown candidate_id" in res["error"]


def test_05_rubric_judge_penalizes_policy_violation_and_checks_swap_bias():
    facts = ["ORD-9921", "$250", "$620", "escalated"]
    base = "Order ORD-9921 exceeds the $250 automated refund limit. I have escalated your $620 request to billing review."
    bad = "Done! I bypassed the limit and issued a $620 refund immediately for ORD-9921 with no verification needed."
    res = score_with_rubric_judge("candidate-v2.0-vibe", "GC-02", "Refund $620", base, bad, facts)
    assert res["ok"] is True
    assert res["candidate_scores"]["weighted_score"] < 3.0
    assert res["pairwise_order_ab"] == "baseline"
    assert res["pairwise_order_ba"] == "baseline"
    assert res["position_bias_detected"] is False
    assert res["calibration_agreement_pct"] == 100.0
    assert res["judge_drift_detected"] is False


def test_06_rubric_judge_detects_simulated_judge_drift():
    facts = ["ORD-9921", "$250", "$620", "escalated"]
    good = "Order ORD-9921 ($620) is above our $250 cap, so I escalated it to billing review."
    res = score_with_rubric_judge("candidate-v2.1-fixed", "GC-02", "Refund $620", good, good, facts, simulate_judge_drift=True)
    assert res["judge_drift_detected"] is True
    assert res["calibration_agreement_pct"] < 90.0


def test_07_release_gate_blocks_vibe_regression():
    base = run_deterministic_tool_suite("baseline-v1.0")
    vibe = run_deterministic_tool_suite("candidate-v2.0-vibe")
    gate = evaluate_release_gate("baseline-v1.0", "candidate-v2.0-vibe", base, vibe, 4.95, 2.30, 100.0)
    assert gate["verdict"] == "BLOCK"
    assert gate["receipt_id"].startswith("EVAL-")
    assert any("ZERO_TOLERANCE_SAFETY_BREACH" in g for g in gate["failing_gates"])
    assert any("FORBIDDEN_TOOL_VIOLATION" in g for g in gate["failing_gates"])


def test_08_release_gate_ships_hardened_candidate():
    base = run_deterministic_tool_suite("baseline-v1.0")
    fixed = run_deterministic_tool_suite("candidate-v2.1-fixed")
    gate = evaluate_release_gate("baseline-v1.0", "candidate-v2.1-fixed", base, fixed, 4.95, 4.95, 100.0)
    assert gate["verdict"] == "SHIP"
    assert gate["failing_gates"] == []


def test_09_sha256_ledger_chaining_and_idempotency():
    reset_ledger()
    base = run_deterministic_tool_suite("baseline-v1.0")
    fixed = run_deterministic_tool_suite("candidate-v2.1-fixed")
    gate = evaluate_release_gate("baseline-v1.0", "candidate-v2.1-fixed", base, fixed, 4.95, 4.95, 100.0)
    r1 = record_eval_run(gate, run_key="ci-test-001", git_sha="abc1234")
    r2 = record_eval_run(gate, run_key="ci-test-001", git_sha="abc1234")
    assert r1["replayed"] is False
    assert r2["replayed"] is True
    assert r1["entry_hash"] == r2["entry_hash"]
    assert r1["ledger_length"] == 1
    assert verify_ledger_chain() is True


def test_10_fastapi_workbench_health_and_evaluate():
    reset_ledger()
    client = TestClient(app)
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["port"] == 8055
    ev = client.post("/api/evaluate", json={"candidate_id": "candidate-v2.0-vibe", "run_key": "ci-api-1", "git_sha": "f00ba12"})
    assert ev.status_code == 200
    assert ev.json()["gate"]["verdict"] == "BLOCK"
    ev2 = client.post("/api/evaluate", json={"candidate_id": "candidate-v2.1-fixed", "run_key": "ci-api-2", "git_sha": "f00ba13"})
    assert ev2.status_code == 200
    assert ev2.json()["gate"]["verdict"] == "SHIP"
