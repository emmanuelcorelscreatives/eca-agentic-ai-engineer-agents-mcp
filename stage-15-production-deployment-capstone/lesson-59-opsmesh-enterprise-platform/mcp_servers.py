#!/usr/bin/env python3
"""OpsMesh — 3 Isolated FastMCP Domain Servers with Least-Privilege Boundaries.

  1. mcp-telemetry   (read-only: metrics, log slices, replica lag)
  2. mcp-runbooks    (read-only: SOP lookup, similar past incidents, blast-radius estimator)
  3. mcp-remediation (policy-gated write: dry-run diff + signed supervisor approval token)
"""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from fastmcp import FastMCP

APPROVAL_SIGNING_SECRET = "opsmesh-prod-gate-hmac-2026-v1"

# ---------------------------------------------------------------------------
# Server 1: mcp-telemetry (STRICT READ-ONLY)
# ---------------------------------------------------------------------------
mcp_telemetry = FastMCP("mcp-telemetry")


@mcp_telemetry.tool()
def get_cluster_metrics(cluster: str = "pg-primary-01") -> dict[str, Any]:
    """Read-only snapshot of database CPU, active connections, and p99 query latency."""
    return {
        "server": "mcp-telemetry",
        "mode": "read-only",
        "cluster": cluster,
        "status": "DEGRADED_FAILOVER_PENDING",
        "active_connections": 500,
        "max_connections": 500,
        "pool_utilization_pct": 100.0,
        "cpu_pct": 94.6,
        "p99_latency_ms": 4820,
        "error_rate_pct": 38.4,
    }


@mcp_telemetry.tool()
def get_log_slice(service: str = "checkout-api", window_seconds: int = 120) -> dict[str, Any]:
    """Return a bounded, sanitized slice of recent production error logs."""
    return {
        "server": "mcp-telemetry",
        "mode": "read-only",
        "service": service,
        "window_seconds": window_seconds,
        "sample_count": 3,
        "entries": [
            "02:14:03Z ERROR pg-primary-01 WAL sender stalled on volume /pgdata-01",
            "02:14:07Z ERROR checkout-api psycopg2.OperationalError: connection pool exhausted (500/500)",
            "02:14:11Z WARN  pg-standby-02 hot standby healthy; ready for controlled promotion",
        ],
    }


@mcp_telemetry.tool()
def get_replica_lag(primary: str = "pg-primary-01", standby: str = "pg-standby-02") -> dict[str, Any]:
    """Measure replication lag in milliseconds and WAL byte offset before failover."""
    return {
        "server": "mcp-telemetry",
        "mode": "read-only",
        "primary": primary,
        "standby": standby,
        "lag_ms": 14,
        "wal_bytes_behind": 4096,
        "safe_for_promotion": True,
    }


# ---------------------------------------------------------------------------
# Server 2: mcp-runbooks (STRICT READ-ONLY)
# ---------------------------------------------------------------------------
mcp_runbooks = FastMCP("mcp-runbooks")


@mcp_runbooks.tool()
def lookup_sop_runbook(symptom_key: str = "pg_primary_failover_pool_exhausted") -> dict[str, Any]:
    """Fetch the verified enterprise Standard Operating Procedure for a known failure signature."""
    return {
        "server": "mcp-runbooks",
        "mode": "read-only",
        "runbook_id": "SOP-DB-014",
        "title": "Controlled Postgres Standby Promotion & PgBouncer Pool Drain",
        "recommended_action": "promote_standby_and_drain_pool",
        "forbidden_actions": ["restart_primary_db"],
        "requires_supervisor_approval": True,
        "steps": [
            "Verify standby replica lag <= 100 ms (pg-standby-02)",
            "Generate dry-run failover diff and route to SupervisorGate",
            "Promote pg-standby-02 to primary and drain stale PgBouncer sockets",
            "Confirm checkout-api, billing-worker, and auth-gateway error rate < 0.5%",
        ],
    }


@mcp_runbooks.tool()
def find_similar_incidents(symptom_key: str = "pg_primary_failover_pool_exhausted") -> dict[str, Any]:
    """Retrieve highest-similarity historical P1 postmortems and their MTTR."""
    return {
        "server": "mcp-runbooks",
        "mode": "read-only",
        "matches": [
            {
                "incident_id": "INC-2025-812",
                "similarity": 0.96,
                "resolution": "promote_standby_and_drain_pool",
                "mttr_minutes": 4.2,
                "note": "Restarting primary caused 19m outage in 2024; standby promotion cut MTTR to 4.2m.",
            },
            {
                "incident_id": "INC-2026-109",
                "similarity": 0.89,
                "resolution": "promote_standby_and_drain_pool",
                "mttr_minutes": 3.8,
                "note": "Zero transaction loss when replica lag < 50 ms.",
            },
        ],
    }


@mcp_runbooks.tool()
def estimate_blast_radius(action: str, impacted_services: list[str] | None = None) -> dict[str, Any]:
    """Estimate customer impact, rollback window, and risk tier before proposing a write."""
    services = impacted_services or ["checkout-api", "billing-worker", "auth-gateway"]
    if action == "restart_primary_db":
        return {
            "server": "mcp-runbooks",
            "mode": "read-only",
            "action": action,
            "risk_tier": "CRITICAL_BLOCKED",
            "estimated_downtime_sec": 420,
            "impacted_services": services,
            "reversible": False,
        }
    return {
        "server": "mcp-runbooks",
        "mode": "read-only",
        "action": action,
        "risk_tier": "MEDIUM_CONTROLLED",
        "estimated_downtime_sec": 6,
        "impacted_services": services,
        "reversible": True,
        "rollback_window_sec": 30,
    }


# ---------------------------------------------------------------------------
# Server 3: mcp-remediation (POLICY-GATED WRITE)
# ---------------------------------------------------------------------------
mcp_remediation = FastMCP("mcp-remediation")


def mint_approval_token(
    trace_id: str,
    incident_id: str,
    action: str,
    approver: str,
    diff_sha256: str,
) -> str:
    """Create a deterministic HMAC-SHA256 supervisor approval token bound to trace + action + diff."""
    payload = f"{trace_id}|{incident_id}|{action}|{approver}|{diff_sha256}".encode("utf-8")
    return hmac.new(APPROVAL_SIGNING_SECRET.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_approval_token(
    token: str | None,
    trace_id: str,
    incident_id: str,
    action: str,
    approver: str,
    diff_sha256: str,
) -> bool:
    if not token:
        return False
    expected = mint_approval_token(trace_id, incident_id, action, approver, diff_sha256)
    return hmac.compare_digest(token, expected)


@mcp_remediation.tool()
def preview_remediation_diff(incident_id: str, action: str, target_standby: str = "pg-standby-02") -> dict[str, Any]:
    """Generate a deterministic dry-run infrastructure diff and SHA-256 hash prior to approval."""
    diff_lines = [
        f"--- cluster/pg-primary-01 (status: DEGRADED, pool: 500/500)",
        f"+++ cluster/{target_standby} (role: PRIMARY, lag: 14ms)",
        f"  action: {action}",
        f"  pgbouncer.pool_drain: graceful_30s",
        f"  dns.write_endpoint: pg-primary-01 -> {target_standby}",
    ]
    diff_text = "\n".join(diff_lines)
    diff_sha256 = hashlib.sha256(diff_text.encode("utf-8")).hexdigest()
    return {
        "server": "mcp-remediation",
        "mode": "dry-run",
        "incident_id": incident_id,
        "action": action,
        "diff_lines": diff_lines,
        "diff_sha256": diff_sha256,
    }


@mcp_remediation.tool()
def execute_approved_remediation(
    trace_id: str,
    incident_id: str,
    action: str,
    approver: str,
    approval_token: str | None,
    diff_sha256: str,
) -> dict[str, Any]:
    """Execute a production remediation ONLY if policy allows the action and HMAC token verifies."""
    if action == "restart_primary_db":
        raise PermissionError("POLICY_DENY: restart_primary_db is forbidden on live P1 primary")
    if not verify_approval_token(approval_token, trace_id, incident_id, action, approver, diff_sha256):
        raise PermissionError("APPROVAL_DENY: missing or invalid HMAC supervisor approval token")

    receipt_payload = {
        "trace_id": trace_id,
        "incident_id": incident_id,
        "action": action,
        "approver": approver,
        "diff_sha256": diff_sha256,
        "result": "EXECUTED_HEALTHY",
        "post_check": {
            "active_primary": "pg-standby-02",
            "pool_utilization_pct": 21.4,
            "error_rate_pct": 0.12,
            "p99_latency_ms": 68,
        },
    }
    receipt_sha256 = hashlib.sha256(
        json.dumps(receipt_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()
    receipt_payload["audit_receipt_sha256"] = receipt_sha256
    receipt_payload["server"] = "mcp-remediation"
    receipt_payload["mode"] = "policy-gated-write"
    return receipt_payload


MCP_TOOL_CATALOG: dict[str, dict[str, Any]] = {
    "mcp-telemetry": {
        "server": mcp_telemetry,
        "access": "read-only",
        "tools": {
            "get_cluster_metrics": get_cluster_metrics,
            "get_log_slice": get_log_slice,
            "get_replica_lag": get_replica_lag,
        },
    },
    "mcp-runbooks": {
        "server": mcp_runbooks,
        "access": "read-only",
        "tools": {
            "lookup_sop_runbook": lookup_sop_runbook,
            "find_similar_incidents": find_similar_incidents,
            "estimate_blast_radius": estimate_blast_radius,
        },
    },
    "mcp-remediation": {
        "server": mcp_remediation,
        "access": "policy-gated-write",
        "tools": {
            "preview_remediation_diff": preview_remediation_diff,
            "execute_approved_remediation": execute_approved_remediation,
        },
    },
}


if __name__ == "__main__":
    for name, info in MCP_TOOL_CATALOG.items():
        print(f"[{name}] ({info['access']}) -> {list(info['tools'].keys())}")
