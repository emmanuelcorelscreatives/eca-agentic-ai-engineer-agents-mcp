#!/usr/bin/env python3
"""
OpsMesh LaunchGate — FastMCP Release Server (mcp_launch_server.py)
Exposes 4 FastMCP tools for automated CI/CD release orchestration:
  - run_security_audit
  - run_golden_eval_gate
  - evaluate_canary_wave
  - issue_release_receipt
"""
from __future__ import annotations

from dataclasses import asdict
from fastmcp import FastMCP

from security_audit import run_security_audit as _run_security_audit
from eval_gate import run_golden_eval_gate as _run_golden_eval_gate
from canary_launcher import (
    evaluate_canary_wave as _evaluate_canary_wave,
    run_canary_rollout as _run_canary_rollout,
    issue_release_receipt as _issue_release_receipt,
)

mcp = FastMCP("opsmesh-launchgate")


@mcp.tool()
def run_security_audit(candidate: str = "v2.4.0-rc2", hardened: bool = True) -> dict:
    """Run all 6 automated red-team security audit probes on a candidate OpsMesh release."""
    return _run_security_audit(candidate=candidate, hardened=hardened)


@mcp.tool()
def run_golden_eval_gate(candidate: str = "v2.4.0-rc2") -> dict:
    """Evaluate a candidate release against the 10-case golden P1/P2/P3 benchmark & SLA gate."""
    return _run_golden_eval_gate(candidate=candidate)


@mcp.tool()
def evaluate_canary_wave(wave: int, traffic_pct: int, error_rate_pct: float, p95_latency_ms: int) -> dict:
    """Check one progressive canary rollout wave against error-budget and p95 latency SLAs."""
    return asdict(_evaluate_canary_wave(wave, traffic_pct, error_rate_pct, p95_latency_ms))


@mcp.tool()
def issue_release_receipt(candidate: str = "v2.4.0-rc2") -> dict:
    """Execute all 3 launch gates and mint a 64-character SHA-256 signed Release Manifest receipt."""
    sec = _run_security_audit(candidate=candidate, hardened=True)
    ev = _run_golden_eval_gate(candidate=candidate)
    can = _run_canary_rollout(candidate=candidate)
    return _issue_release_receipt(candidate, sec, ev, can)


if __name__ == "__main__":
    mcp.run()
