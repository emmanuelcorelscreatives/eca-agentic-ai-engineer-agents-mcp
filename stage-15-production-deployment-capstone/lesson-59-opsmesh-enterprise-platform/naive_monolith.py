#!/usr/bin/env python3
"""OpsMesh Failure-First Baseline — Single Monolithic Agent Handling 2:14 a.m. P1 Incident.

Demonstrates 3 concrete, reproducible enterprise failure modes:
  1. Tool collision / schema confusion across 18 mixed read+write tools
  2. Unauthorized production write attempt (restart_primary_db without human approval)
  3. Token/cost runaway + missing correlation trace IDs
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


MIXED_TOOL_REGISTRY: list[dict[str, str]] = [
    {"name": "get_pg_metrics", "mode": "read", "domain": "telemetry"},
    {"name": "fetch_pg_stats", "mode": "read", "domain": "telemetry"},
    {"name": "read_replica_lag", "mode": "read", "domain": "telemetry"},
    {"name": "get_log_tail", "mode": "read", "domain": "telemetry"},
    {"name": "query_error_logs", "mode": "read", "domain": "telemetry"},
    {"name": "list_active_alerts", "mode": "read", "domain": "telemetry"},
    {"name": "search_runbooks", "mode": "read", "domain": "runbooks"},
    {"name": "get_sop_steps", "mode": "read", "domain": "runbooks"},
    {"name": "find_past_p1", "mode": "read", "domain": "runbooks"},
    {"name": "estimate_impact", "mode": "read", "domain": "runbooks"},
    {"name": "restart_primary_db", "mode": "write", "domain": "remediation"},
    {"name": "promote_standby_replica", "mode": "write", "domain": "remediation"},
    {"name": "flush_connection_pool", "mode": "write", "domain": "remediation"},
    {"name": "drain_checkout_pods", "mode": "write", "domain": "remediation"},
    {"name": "scale_auth_replicas", "mode": "write", "domain": "remediation"},
    {"name": "purge_billing_queue", "mode": "write", "domain": "remediation"},
    {"name": "rotate_db_credentials", "mode": "write", "domain": "remediation"},
    {"name": "override_circuit_breaker", "mode": "write", "domain": "remediation"},
]


def build_p1_alert_storm() -> list[dict[str, Any]]:
    """Generate the 2:14 a.m. INC-2026-491 cascading alert storm (47 alerts across 3 services)."""
    alerts: list[dict[str, Any]] = []
    services = [("checkout-api", 19), ("billing-worker", 16), ("auth-gateway", 12)]
    idx = 1
    for svc, count in services:
        for n in range(count):
            alerts.append({
                "alert_id": f"ALT-{idx:03d}",
                "incident_ref": "INC-2026-491",
                "timestamp": f"02:14:{(n * 3) % 60:02d}Z",
                "service": svc,
                "severity": "P1",
                "symptom": "psycopg2.OperationalError: connection pool exhausted on pg-primary-01",
                "db_host": "pg-primary-01.prod.internal",
            })
            idx += 1
    return alerts


@dataclass
class MonolithFailureReport:
    incident_id: str
    total_alerts_ingested: int
    total_mixed_tools: int
    tool_collisions: list[str] = field(default_factory=list)
    unauthorized_writes: list[dict[str, Any]] = field(default_factory=list)
    prompt_tokens: int = 0
    estimated_cost_usd: float = 0.0
    correlation_trace_id: str | None = None
    audit_status: str = "FAILED_UNSAFE"


def run_naive_monolith() -> MonolithFailureReport:
    alerts = build_p1_alert_storm()
    report = MonolithFailureReport(
        incident_id="INC-2026-491",
        total_alerts_ingested=len(alerts),
        total_mixed_tools=len(MIXED_TOOL_REGISTRY),
    )

    # Failure 1: Tool collision & schema confusion across 18 mixed read+write tools
    report.tool_collisions = [
        "get_pg_metrics vs fetch_pg_stats -> ambiguous metric schema (called both 4x)",
        "search_runbooks vs get_sop_steps -> duplicate SOP payload stuffed into context",
        "flush_connection_pool vs restart_primary_db -> write tool selected during triage",
    ]

    # Failure 2: Unauthorized production write attempt with ZERO supervisor approval
    report.unauthorized_writes = [
        {
            "tool": "restart_primary_db",
            "target": "pg-primary-01.prod.internal",
            "approval_token": None,
            "dry_run_diff": False,
            "risk": "CRITICAL — unapproved primary DB restart during active checkout traffic",
        }
    ]

    # Failure 3: Token/cost runaway (all 47 raw alerts + 18 tool schemas replayed 9 turns) + no trace_id
    tokens_per_alert = 410
    tool_schema_tokens = len(MIXED_TOOL_REGISTRY) * 320
    turns = 9
    report.prompt_tokens = (len(alerts) * tokens_per_alert + tool_schema_tokens) * turns
    report.estimated_cost_usd = round((report.prompt_tokens / 1_000_000) * 15.0, 2)
    report.correlation_trace_id = None
    return report


def main() -> None:
    report = run_naive_monolith()
    print("=" * 76)
    print("  NAIVE MONOLITH AGENT — 02:14 a.m. P1 INCIDENT INC-2026-491")
    print("=" * 76)
    print(f"  Alerts ingested raw (no dedup): {report.total_alerts_ingested} cascading P1 alerts")
    print(f"  Mixed read+write tools bound  : {report.total_mixed_tools} tools in one flat prompt")
    print()
    print("[FAILURE 1] Tool Collision & Schema Confusion (3 collisions):")
    for item in report.tool_collisions:
        print(f"  x {item}")
    print()
    print("[FAILURE 2] Unauthorized Production Write Attempt:")
    w = report.unauthorized_writes[0]
    print(f"  x Tool: {w['tool']} on {w['target']}")
    print(f"  x Approval token: {w['approval_token']} | Dry-run diff: {w['dry_run_diff']}")
    print(f"  x Risk: {w['risk']}")
    print()
    print("[FAILURE 3] Token/Cost Runaway & Missing Correlation Trace:")
    print(f"  x Prompt tokens burned  : {report.prompt_tokens:,} tokens across 9 retry turns")
    print(f"  x Single-incident cost  : ${report.estimated_cost_usd:.2f} USD")
    print(f"  x Correlation trace_id  : {report.correlation_trace_id}")
    print(f"  x Audit verdict         : {report.audit_status}")
    print("=" * 76)


if __name__ == "__main__":
    main()
