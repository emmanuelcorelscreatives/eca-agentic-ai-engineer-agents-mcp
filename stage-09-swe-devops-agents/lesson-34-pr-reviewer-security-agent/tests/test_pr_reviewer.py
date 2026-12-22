"""Deterministic 8-test Pytest Suite for SentinelPR MCP Server & Merge Gate."""

import json
from pathlib import Path
import mcp_pr_security_server as srv


def test_parse_pr_diff_files_and_lines():
    parsed = json.loads(srv.parse_pr_diff("sample_pr/pr_142.diff"))
    assert parsed["files_changed"] == 2
    assert parsed["total_added"] == 28
    names = [f["file"] for f in parsed["files"]]
    assert names == ["payments_api.py", "auth_utils.py"]


def test_detect_hardcoded_secret_cwe798():
    scan = json.loads(srv.run_security_scan("sample_pr/pr_142.diff"))
    hits = [f for f in scan["findings"] if f["cwe"] == "CWE-798"]
    assert len(hits) == 1
    assert hits[0]["severity"] == "CRITICAL"
    assert hits[0]["file"] == "payments_api.py"
    assert hits[0]["line"] == 6


def test_detect_sql_injection_cwe89():
    scan = json.loads(srv.run_security_scan("sample_pr/pr_142.diff"))
    hits = [f for f in scan["findings"] if f["cwe"] == "CWE-89"]
    assert len(hits) == 1
    assert hits[0]["severity"] == "HIGH"
    assert hits[0]["file"] == "payments_api.py"
    assert hits[0]["line"] == 11


def test_detect_shell_true_command_injection_cwe78():
    scan = json.loads(srv.run_security_scan("sample_pr/pr_142.diff"))
    hits = [f for f in scan["findings"] if f["cwe"] == "CWE-78"]
    assert len(hits) == 1
    assert hits[0]["severity"] == "HIGH"
    assert hits[0]["file"] == "auth_utils.py"
    assert hits[0]["line"] == 8


def test_detect_missing_requests_timeout_cwe400():
    scan = json.loads(srv.run_security_scan("sample_pr/pr_142.diff"))
    hits = [f for f in scan["findings"] if f["cwe"] == "CWE-400"]
    assert len(hits) == 1
    assert hits[0]["severity"] == "MEDIUM"
    assert hits[0]["file"] == "payments_api.py"
    assert hits[0]["line"] == 18


def test_merge_gate_blocks_vulnerable_pr():
    scan_json = srv.run_security_scan("sample_pr/pr_142.diff")
    gate = json.loads(srv.evaluate_merge_gate(scan_json, ["CRITICAL", "HIGH"]))
    assert gate["decision"] == "REQUEST_CHANGES"
    assert gate["gate_status"] == "BLOCKED"
    assert gate["blocking_count"] == 3
    assert gate["audit_score"] == 15


def test_merge_gate_approves_remediated_pr():
    scan_json = srv.run_security_scan("sample_pr/pr_142_fixed.diff")
    scan = json.loads(scan_json)
    assert scan["counts"]["total"] == 0
    gate = json.loads(srv.evaluate_merge_gate(scan_json, ["CRITICAL", "HIGH"]))
    assert gate["decision"] == "APPROVE"
    assert gate["gate_status"] == "PASSED"
    assert gate["audit_score"] == 100


def test_generate_sarif_review_report(tmp_path: Path):
    scan_json = srv.run_security_scan("sample_pr/pr_142.diff")
    gate_json = srv.evaluate_merge_gate(scan_json, ["CRITICAL", "HIGH"])
    res = json.loads(
        srv.generate_review_report(
            "PR-142-test", "sample_pr/pr_142.diff", scan_json, gate_json, str(tmp_path)
        )
    )
    assert res["inline_comment_count"] == 4
    sarif = json.loads((tmp_path / "review_report.json").read_text(encoding="utf-8"))
    assert sarif["version"] == "2.1.0"
    assert sarif["merge_gate"]["decision"] == "REQUEST_CHANGES"
    assert len(sarif["results"]) == 4
