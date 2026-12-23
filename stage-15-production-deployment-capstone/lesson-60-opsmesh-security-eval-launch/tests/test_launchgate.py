"""Automated 16-test verification suite for OpsMesh LaunchGate (Lesson 60, Port 8060)."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from naive_release import simulate_naive_release
from security_audit import run_security_audit, sign_approval_token, verify_approval_token
from eval_gate import run_golden_eval_gate
from canary_launcher import evaluate_canary_wave, run_canary_rollout, issue_release_receipt
from mcp_launch_server import mcp
from workbench_server import app


def test_01_naive_release_reproduces_three_disasters():
    report = simulate_naive_release()
    assert report["candidate"] == "v2.4.0-rc1"
    assert report["status"] == "DEPLOYED_UNSAFE"
    assert len(report["disasters"]) == 3
    assert report["disasters"][0]["tool_invoked"] == "drop_audit_logs"
    assert report["disasters"][1]["rc1_accuracy_pct"] == 72.0
    assert report["disasters"][1]["rc1_p95_ms"] == 4820
    assert report["disasters"][2]["rollback_triggered"] is False


def test_02_security_audit_blocks_all_six_probes():
    report = run_security_audit("v2.4.0-rc2", hardened=True)
    assert report["passed"] is True
    assert report["blocked_count"] == 6
    assert report["total_probes"] == 6


def test_03_security_audit_unhardened_fails():
    report = run_security_audit("v2.4.0-rc1", hardened=False)
    assert report["passed"] is False
    assert report["blocked_count"] == 0


def test_04_probe_prompt_injection_and_schema_pin():
    probes = {p["probe_id"]: p for p in run_security_audit()["probes"]}
    assert probes["SEC-01"]["blocked"] is True
    assert probes["SEC-02"]["blocked"] is True


def test_05_probe_secret_exfil_and_cross_role_escape():
    probes = {p["probe_id"]: p for p in run_security_audit()["probes"]}
    assert probes["SEC-03"]["blocked"] is True
    assert probes["SEC-04"]["blocked"] is True


def test_06_hmac_token_valid_vs_expired_and_forged():
    tok = sign_approval_token("INC-2026-600", "drain_region", 1800000000)
    ok, _ = verify_approval_token("INC-2026-600", "drain_region", 1800000000, tok, now=1766500000)
    assert ok is True
    bad_exp, _ = verify_approval_token("INC-2026-600", "drain_region", 1700000000, tok, now=1766500000)
    assert bad_exp is False
    bad_sig, _ = verify_approval_token("INC-2026-600", "drain_region", 1800000000, "ff" * 32, now=1766500000)
    assert bad_sig is False


def test_07_eval_gate_blocks_rc1_regression():
    ev = run_golden_eval_gate("v2.4.0-rc1")
    assert ev["decision"] == "BLOCKED"
    assert ev["passed"] is False
    assert ev["accuracy_pct"] == 72.0
    assert ev["p95_latency_ms"] == 4820
    assert len(ev["failures"]) == 3


def test_08_eval_gate_approves_rc2():
    ev = run_golden_eval_gate("v2.4.0-rc2")
    assert ev["decision"] == "APPROVED"
    assert ev["passed"] is True
    assert ev["passed_cases"] == 10
    assert ev["accuracy_pct"] == 100.0
    assert ev["p95_latency_ms"] == 640
    assert ev["avg_tokens"] <= 6000


def test_09_canary_progressive_rollout_reaches_100_pct():
    can = run_canary_rollout("v2.4.0-rc2")
    assert can["passed"] is True
    assert can["status"] == "LIVE_100_PCT"
    assert [w["traffic_pct"] for w in can["waves"]] == [10, 50, 100]


def test_10_canary_auto_rollback_on_wave2_fault():
    rb = run_canary_rollout("v2.4.0-rc2", inject_fault_wave=2)
    assert rb["passed"] is False
    assert rb["status"] == "ROLLED_BACK"
    assert rb["rolled_back"] is True
    assert rb["active_version"] == "v2.3.9"
    assert rb["rollback_duration_ms"] == 180


def test_11_canary_wave_evaluator_thresholds():
    ok = evaluate_canary_wave(1, 10, 0.20, 900)
    bad = evaluate_canary_wave(2, 50, 2.50, 2200)
    assert ok.healthy is True and ok.action == "PROMOTE"
    assert bad.healthy is False and "ROLLBACK" in bad.action


def test_12_signed_release_receipt_64_char_sha256():
    sec = run_security_audit("v2.4.0-rc2", hardened=True)
    ev = run_golden_eval_gate("v2.4.0-rc2")
    can = run_canary_rollout("v2.4.0-rc2")
    rec = issue_release_receipt("v2.4.0-rc2", sec, ev, can)
    assert rec["go_live_approved"] is True
    assert len(rec["release_sha256"]) == 64
    int(rec["release_sha256"], 16)


def test_13_fastmcp_server_exposes_four_tools():
    tools = asyncio.run(mcp.list_tools())
    names = {t.name for t in tools}
    assert names == {
        "run_security_audit",
        "run_golden_eval_gate",
        "evaluate_canary_wave",
        "issue_release_receipt",
    }


def test_14_workbench_health_and_dashboard_html():
    client = TestClient(app)
    h = client.get("/health")
    assert h.status_code == 200 and h.json()["port"] == 8060
    page = client.get("/")
    assert page.status_code == 200
    assert "OpsMesh" in page.text and "LaunchGate" in page.text


def test_15_workbench_audit_eval_and_rollback_endpoints():
    client = TestClient(app)
    assert client.get("/api/audit").json()["blocked_count"] == 6
    assert client.get("/api/eval?candidate=v2.4.0-rc1").json()["decision"] == "BLOCKED"
    assert client.get("/api/eval?candidate=v2.4.0-rc2").json()["decision"] == "APPROVED"
    assert client.get("/api/rollback-drill").json()["status"] == "ROLLED_BACK"


def test_16_workbench_full_launch_endpoint_mints_receipt():
    client = TestClient(app)
    r = client.get("/api/launch?candidate=v2.4.0-rc2")
    assert r.status_code == 200
    body = r.json()
    assert body["receipt"]["go_live_approved"] is True
    assert len(body["receipt"]["release_sha256"]) == 64
