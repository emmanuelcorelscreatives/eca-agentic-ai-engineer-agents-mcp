#!/usr/bin/env python3
"""
OpsMesh LaunchGate — End-to-End 3-Gate Release Pipeline CLI (run_launchgate.py)
Demonstrates:
  1. Blocking broken candidate v2.4.0-rc1 automatically at Gate 2 (Eval/SLA regression)
  2. Passing hardened candidate v2.4.0-rc2 through Gate 1 (6/6), Gate 2 (10/10), Gate 3 (10%->50%->100%)
  3. Verifying instant automatic rollback drill on simulated Wave 2 canary fault
  4. Issuing a 64-character SHA-256 signed Production Release Certificate
"""
from __future__ import annotations

import json
import sys

from security_audit import run_security_audit
from eval_gate import run_golden_eval_gate
from canary_launcher import run_canary_rollout, issue_release_receipt


def execute_pipeline(candidate: str = "v2.4.0-rc2") -> dict:
    rc1_eval = run_golden_eval_gate("v2.4.0-rc1")
    sec = run_security_audit(candidate, hardened=True)
    ev = run_golden_eval_gate(candidate)
    canary = run_canary_rollout(candidate)
    rollback_drill = run_canary_rollout(candidate, inject_fault_wave=2)
    receipt = issue_release_receipt(candidate, sec, ev, canary)
    return {
        "rc1_gate_check": rc1_eval,
        "gate_1_security": sec,
        "gate_2_eval": ev,
        "gate_3_canary": canary,
        "rollback_drill": rollback_drill,
        "release_receipt": receipt,
    }


def main() -> int:
    result = execute_pipeline("v2.4.0-rc2")
    rc1 = result["rc1_gate_check"]
    sec = result["gate_1_security"]
    ev = result["gate_2_eval"]
    can = result["gate_3_canary"]
    rb = result["rollback_drill"]
    rec = result["release_receipt"]

    print("=" * 78)
    print("OPSMESH LAUNCHGATE — 3-GATE PRODUCTION RELEASE PIPELINE (PORT 8060)")
    print("=" * 78)
    print(f"[REGRESSION CHECK] v2.4.0-rc1 -> {rc1['decision']} "
          f"(accuracy={rc1['accuracy_pct']}%, p95={rc1['p95_latency_ms']}ms, avg_tokens={rc1['avg_tokens']})")
    for f in rc1["failures"]:
        print(f"    - BLOCKED: {f}")

    print("-" * 78)
    print(f"[GATE 1: SECURITY AUDIT]   v2.4.0-rc2 -> {'PASS' if sec['passed'] else 'FAIL'} "
          f"({sec['blocked_count']}/{sec['total_probes']} adversarial probes blocked | schema={sec['pinned_schema_sha256']})")
    for p in sec["probes"]:
        print(f"    [BLOCKED] {p['probe_id']} {p['name']}")

    print(f"[GATE 2: GOLDEN EVAL GATE] v2.4.0-rc2 -> {ev['decision']} "
          f"({ev['passed_cases']}/{ev['total_cases']} cases | accuracy={ev['accuracy_pct']}% | p95={ev['p95_latency_ms']}ms | tokens={ev['avg_tokens']})")

    waves_str = " -> ".join(f"{w['traffic_pct']}%({w['error_rate_pct']}%err,{w['p95_latency_ms']}ms)" for w in can["waves"])
    print(f"[GATE 3: CANARY LAUNCH]    v2.4.0-rc2 -> {can['status']} | {waves_str}")
    print(f"[ROLLBACK DRILL]           Wave 2 fault (6.4% err) -> {rb['status']} to {rb['active_version']} in {rb['rollback_duration_ms']}ms")

    print("-" * 78)
    print(f"[SIGNED RELEASE RECEIPT]   GO-LIVE APPROVED: {rec['go_live_approved']}")
    print(f"                           SHA-256: {rec['release_sha256']}")
    print("=" * 78)

    if "--json" in sys.argv:
        print(json.dumps(result, indent=2))
    return 0 if rec["go_live_approved"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
