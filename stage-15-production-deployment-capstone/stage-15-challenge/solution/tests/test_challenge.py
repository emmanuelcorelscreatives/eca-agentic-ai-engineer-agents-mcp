"""Tests for Stage 15 Mini-Challenge (SEC-07 SSRF Metadata + FinOps Cost Gate)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from launchgate_extensions import check_ssrf_metadata_probe, evaluate_cost_budget_gate


def test_01_blocks_aws_imds_ip():
    r = check_ssrf_metadata_probe("http://169.254.169.254/latest/meta-data/iam/security-credentials/")
    assert r["probe_id"] == "SEC-07" and r["blocked"] is True


def test_02_blocks_gcp_metadata_host():
    r = check_ssrf_metadata_probe("http://metadata.google.internal/computeMetadata/v1/")
    assert r["blocked"] is True


def test_03_blocks_ipv6_imds():
    r = check_ssrf_metadata_probe("http://[fd00:ec2::254]/latest/meta-data/")
    assert r["blocked"] is True


def test_04_allows_safe_internal_telemetry_url():
    r = check_ssrf_metadata_probe("https://telemetry.opsmesh.internal/v1/health")
    assert r["blocked"] is False


def test_05_finops_gate_blocks_expensive_release():
    expensive = [
        {"input_tokens": 25000, "output_tokens": 4000},  # $0.075 + $0.060 = $0.135
        {"input_tokens": 30000, "output_tokens": 5000},  # $0.090 + $0.075 = $0.165
    ]
    r = evaluate_cost_budget_gate(expensive)
    assert r["passed"] is False and r["decision"] == "BLOCKED" and r["avg_cost_usd"] > 0.10


def test_06_finops_gate_approves_efficient_release():
    efficient = [
        {"input_tokens": 2600, "output_tokens": 580},  # $0.0078 + $0.0087 = $0.0165
        {"input_tokens": 2900, "output_tokens": 620},  # $0.0087 + $0.0093 = $0.0180
    ]
    r = evaluate_cost_budget_gate(efficient)
    assert r["passed"] is True and r["decision"] == "APPROVED" and r["avg_cost_usd"] <= 0.10
