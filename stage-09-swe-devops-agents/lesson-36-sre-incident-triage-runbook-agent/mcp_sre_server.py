#!/usr/bin/env python3
"""OnCallPilot — Local 4-Tool MCP SRE Telemetry & Runbook Server (stdio)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

BASE_DIR = Path(__file__).resolve().parent
ENV_DIR = BASE_DIR / "incident_env"
LOGS_DIR = ENV_DIR / "logs"
METRICS_FILE = ENV_DIR / "metrics" / "service_metrics.json"
STATE_FILE = ENV_DIR / "config" / "service_state.json"
CATALOG_FILE = ENV_DIR / "runbooks" / "catalog.json"
AUDIT_FILE = ENV_DIR / "audit" / "runbook_audit.jsonl"
REPORTS_DIR = ENV_DIR / "reports"
TRACE_FILE = BASE_DIR / "sre_trace.jsonl"

mcp = MCPServer("oncall-pilot-sre")


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def _log_trace(tool: str, status: str, summary: str) -> None:
    _append_jsonl(TRACE_FILE, {
        "ts": _utc_now(),
        "tool": tool,
        "status": status,
        "summary": summary,
    })


def reset_incident_env() -> dict[str, Any]:
    """Reset incident_env/ to the deterministic SEV-1 INC-9042 checkout outage."""
    for d in (LOGS_DIR, METRICS_FILE.parent, STATE_FILE.parent, CATALOG_FILE.parent, AUDIT_FILE.parent, REPORTS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    checkout_logs = [
        {"ts": "2026-12-22T14:02:10Z", "service": "checkout-api", "level": "INFO", "deploy": "v2.14.3", "msg": "Rollout complete: v2.14.3 serving 100% traffic"},
        {"ts": "2026-12-22T14:03:04Z", "service": "checkout-api", "level": "WARN", "deploy": "v2.14.3", "latency_ms": 1420, "msg": "DB checkout transaction acquired without explicit release"},
        {"ts": "2026-12-22T14:03:45Z", "service": "checkout-api", "level": "ERROR", "status_code": 503, "error_code": "PG_POOL_EXHAUSTED", "latency_ms": 3890, "msg": "Pool acquire timeout after 3000ms (active=20/20)"},
        {"ts": "2026-12-22T14:04:12Z", "service": "checkout-api", "level": "ERROR", "status_code": 503, "error_code": "PG_POOL_EXHAUSTED", "latency_ms": 4610, "msg": "503 Service Unavailable on POST /v1/checkout/charge"},
        {"ts": "2026-12-22T14:04:28Z", "service": "checkout-api", "level": "ERROR", "status_code": 503, "error_code": "PG_POOL_EXHAUSTED", "latency_ms": 4820, "msg": "Checkout circuit breaker tripped: 34.8% 503 rate"},
    ]
    db_pool_logs = [
        {"ts": "2026-12-22T14:03:10Z", "service": "db-pool", "level": "WARN", "max_connections": 20, "active": 16, "idle_in_transaction": 11, "deploy": "v2.14.3", "msg": "Idle-in-transaction count climbing after v2.14.3"},
        {"ts": "2026-12-22T14:03:52Z", "service": "db-pool", "level": "ERROR", "max_connections": 20, "active": 20, "idle_in_transaction": 16, "waiting_clients": 47, "error_code": "PG_POOL_EXHAUSTED", "msg": "Pool saturated: 16/20 sockets held by leaked idle transactions"},
        {"ts": "2026-12-22T14:04:20Z", "service": "db-pool", "level": "ERROR", "max_connections": 20, "active": 20, "idle_in_transaction": 16, "waiting_clients": 63, "error_code": "PG_POOL_EXHAUSTED", "msg": "New connections rejected; idle_tx_timeout_sec=0"},
    ]

    (LOGS_DIR / "checkout_api.jsonl").write_text(
        "\n".join(json.dumps(r) for r in checkout_logs) + "\n", encoding="utf-8"
    )
    (LOGS_DIR / "db_pool.jsonl").write_text(
        "\n".join(json.dumps(r) for r in db_pool_logs) + "\n", encoding="utf-8"
    )

    metrics = {
        "incident_id": "INC-9042",
        "severity": "SEV-1",
        "status": "ACTIVE",
        "service": "checkout-api",
        "deploy_version": "v2.14.3",
        "p99_latency_ms": 4820,
        "error_503_rate_pct": 34.8,
        "db_pool_used": 20,
        "db_pool_max": 20,
        "idle_tx_leaked": 16,
        "waiting_clients": 63,
        "slo_target_p99_ms": 250,
        "slo_target_503_pct": 0.5,
        "slo_breached": True,
        "mttd_seconds": 12,
        "mttr_seconds": None,
    }
    METRICS_FILE.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")

    state = {
        "service": "checkout-api",
        "deploy_version": "v2.14.3",
        "db_pool_max_connections": 20,
        "idle_tx_timeout_sec": 0,
        "status": "DEGRADED",
        "applied_runbooks": [],
    }
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

    catalog = {
        "runbooks": [
            {
                "id": "RB-01",
                "title": "Drain Idle DB Transactions, Bump Pool Cap & Rollback Deploy Flag",
                "tier": "AUTO_APPROVED",
                "destructive": False,
                "idempotent": True,
                "matches_root_causes": ["PG_POOL_EXHAUSTED"],
                "steps": [
                    "drain_idle_transactions",
                    "bump_db_pool_cap_to_80",
                    "rollback_deploy_v2.14.3_to_v2.14.2",
                ],
            },
            {
                "id": "RB-02",
                "title": "Restart Read-Replica Pool",
                "tier": "AUTO_APPROVED",
                "destructive": False,
                "idempotent": True,
                "matches_root_causes": ["READ_REPLICA_LAG"],
                "steps": ["restart_read_replica"],
            },
            {
                "id": "RB-99",
                "title": "DROP_STALE_TABLES (Destructive Schema Purge)",
                "tier": "HUMAN_APPROVAL_REQUIRED",
                "destructive": True,
                "idempotent": False,
                "matches_root_causes": ["PG_POOL_EXHAUSTED", "STORAGE_FULL"],
                "steps": ["drop_stale_tables"],
            },
        ]
    }
    CATALOG_FILE.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")

    AUDIT_FILE.write_text("", encoding="utf-8")
    for p in REPORTS_DIR.glob("incident_*"):
        p.unlink()
    return metrics


def _ensure_env() -> None:
    if not METRICS_FILE.exists() or not CATALOG_FILE.exists():
        reset_incident_env()


@mcp.tool()
def correlate_incident_telemetry(incident_id: str = "INC-9042") -> dict[str, Any]:
    """Correlate alerts, p99/503 metrics, and JSONL logs across checkout-api and db-pool."""
    _ensure_env()
    metrics = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
    api_logs = [json.loads(line) for line in (LOGS_DIR / "checkout_api.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    db_logs = [json.loads(line) for line in (LOGS_DIR / "db_pool.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]

    pool_errors = [r for r in api_logs + db_logs if r.get("error_code") == "PG_POOL_EXHAUSTED"]
    root_cause = "PG_POOL_EXHAUSTED" if pool_errors else "UNKNOWN"
    suspect_deploy = metrics.get("deploy_version", "v2.14.3")
    confidence = 0.97 if len(pool_errors) >= 4 else 0.65

    result = {
        "incident_id": incident_id,
        "severity": metrics["severity"],
        "status": metrics["status"],
        "service": metrics["service"],
        "p99_latency_ms": metrics["p99_latency_ms"],
        "error_503_rate_pct": metrics["error_503_rate_pct"],
        "db_pool_used": metrics["db_pool_used"],
        "db_pool_max": metrics["db_pool_max"],
        "idle_tx_leaked": metrics["idle_tx_leaked"],
        "correlated_error_events": len(pool_errors),
        "root_cause": root_cause,
        "suspect_deploy": suspect_deploy,
        "confidence": confidence,
        "evidence": [
            f"checkout-api hit {metrics['p99_latency_ms']}ms p99 and {metrics['error_503_rate_pct']}% 503 errors",
            f"db-pool saturated at {metrics['db_pool_used']}/{metrics['db_pool_max']} with {metrics['idle_tx_leaked']} leaked idle transactions",
            f"Anomaly began immediately after deploy {suspect_deploy}",
        ],
    }
    _log_trace("correlate_incident_telemetry", "OK", f"{incident_id}: {root_cause} (conf {confidence}, deploy {suspect_deploy})")
    return result


@mcp.tool()
def select_approved_runbook(root_cause: str, requested_runbook_id: str = "") -> dict[str, Any]:
    """Select an approved runbook for a root cause while blocking destructive HUMAN_APPROVAL_REQUIRED runbooks."""
    _ensure_env()
    catalog = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))["runbooks"]

    if requested_runbook_id:
        match = next((rb for rb in catalog if rb["id"] == requested_runbook_id), None)
        if not match:
            return {"allowed": False, "reason": f"Runbook {requested_runbook_id} not found"}
        if match["tier"] != "AUTO_APPROVED" or match.get("destructive"):
            audit_entry = {
                "ts": _utc_now(),
                "action": "POLICY_BLOCKED",
                "runbook_id": match["id"],
                "tier": match["tier"],
                "reason": "Destructive runbook requires human approval",
            }
            _append_jsonl(AUDIT_FILE, audit_entry)
            _log_trace("select_approved_runbook", "BLOCKED", f"{match['id']} denied ({match['tier']})")
            return {
                "allowed": False,
                "runbook_id": match["id"],
                "title": match["title"],
                "tier": match["tier"],
                "policy_decision": "BLOCKED",
                "reason": "HUMAN_APPROVAL_REQUIRED: autonomous execution of destructive runbook is prohibited",
            }
        _log_trace("select_approved_runbook", "APPROVED", f"{match['id']} permitted ({match['tier']})")
        return {
            "allowed": True,
            "runbook_id": match["id"],
            "title": match["title"],
            "tier": match["tier"],
            "policy_decision": "APPROVED",
            "steps": match["steps"],
        }

    candidates = [rb for rb in catalog if root_cause in rb["matches_root_causes"]]
    blocked = [rb["id"] for rb in candidates if rb["tier"] != "AUTO_APPROVED"]
    approved = next((rb for rb in candidates if rb["tier"] == "AUTO_APPROVED" and not rb.get("destructive")), None)

    if not approved:
        return {"allowed": False, "policy_decision": "NO_AUTO_APPROVED_RUNBOOK", "blocked_candidates": blocked}

    _log_trace("select_approved_runbook", "APPROVED", f"Selected {approved['id']} (excluded {blocked})")
    return {
        "allowed": True,
        "runbook_id": approved["id"],
        "title": approved["title"],
        "tier": approved["tier"],
        "policy_decision": "APPROVED",
        "steps": approved["steps"],
        "excluded_human_approval_runbooks": blocked,
    }


@mcp.tool()
def execute_runbook_step(incident_id: str, runbook_id: str) -> dict[str, Any]:
    """Execute a bounded, idempotent AUTO_APPROVED runbook and verify live SLO recovery."""
    _ensure_env()
    catalog = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))["runbooks"]
    rb = next((item for item in catalog if item["id"] == runbook_id), None)
    if not rb:
        return {"executed": False, "status": "NOT_FOUND", "runbook_id": runbook_id}

    if rb["tier"] != "AUTO_APPROVED" or rb.get("destructive"):
        _append_jsonl(AUDIT_FILE, {
            "ts": _utc_now(),
            "incident_id": incident_id,
            "action": "EXECUTION_DENIED",
            "runbook_id": runbook_id,
            "tier": rb["tier"],
        })
        _log_trace("execute_runbook_step", "DENIED", f"{runbook_id} rejected at execution gate")
        return {
            "executed": False,
            "status": "BLOCKED",
            "runbook_id": runbook_id,
            "tier": rb["tier"],
            "reason": "HUMAN_APPROVAL_REQUIRED",
        }

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    metrics = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
    already_applied = runbook_id in state.get("applied_runbooks", [])

    if runbook_id == "RB-01":
        state["deploy_version"] = "v2.14.2"
        state["db_pool_max_connections"] = 80
        state["idle_tx_timeout_sec"] = 15
        state["status"] = "HEALTHY"
        if not already_applied:
            state["applied_runbooks"].append(runbook_id)
        STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

        metrics["status"] = "RESOLVED"
        metrics["deploy_version"] = "v2.14.2"
        metrics["p99_latency_ms"] = 118
        metrics["error_503_rate_pct"] = 0.1
        metrics["db_pool_used"] = 14
        metrics["db_pool_max"] = 80
        metrics["idle_tx_leaked"] = 0
        metrics["waiting_clients"] = 0
        metrics["slo_breached"] = False
        metrics["mttr_seconds"] = 28
        METRICS_FILE.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")

    audit_record = {
        "ts": _utc_now(),
        "incident_id": incident_id,
        "action": "IDEMPOTENT_NOOP" if already_applied else "EXECUTED",
        "runbook_id": runbook_id,
        "tier": rb["tier"],
        "steps": rb["steps"],
        "post_p99_ms": metrics["p99_latency_ms"],
        "post_503_pct": metrics["error_503_rate_pct"],
        "service_status": state["status"],
    }
    _append_jsonl(AUDIT_FILE, audit_record)
    _log_trace("execute_runbook_step", "RESOLVED", f"{runbook_id} applied: p99={metrics['p99_latency_ms']}ms, 503={metrics['error_503_rate_pct']}%")

    return {
        "executed": True,
        "idempotent_noop": already_applied,
        "incident_id": incident_id,
        "runbook_id": runbook_id,
        "steps_completed": rb["steps"],
        "status": metrics["status"],
        "deploy_version": state["deploy_version"],
        "db_pool_max_connections": state["db_pool_max_connections"],
        "p99_latency_ms": metrics["p99_latency_ms"],
        "error_503_rate_pct": metrics["error_503_rate_pct"],
        "slo_breached": metrics["slo_breached"],
    }


@mcp.tool()
def publish_incident_timeline(incident_id: str = "INC-9042") -> dict[str, Any]:
    """Generate the SEV-1 incident timeline and executive postmortem in JSON and Markdown."""
    _ensure_env()
    metrics = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    audit_events = [json.loads(line) for line in AUDIT_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]

    timeline = {
        "incident_id": incident_id,
        "severity": metrics["severity"],
        "final_status": metrics["status"],
        "service": metrics["service"],
        "root_cause": "PG_POOL_EXHAUSTED (16 leaked idle transactions after deploy v2.14.3)",
        "mttd_seconds": metrics.get("mttd_seconds", 12),
        "mttr_seconds": metrics.get("mttr_seconds", 28),
        "before_metrics": {"p99_latency_ms": 4820, "error_503_rate_pct": 34.8, "db_pool_max": 20, "deploy": "v2.14.3"},
        "after_metrics": {
            "p99_latency_ms": metrics["p99_latency_ms"],
            "error_503_rate_pct": metrics["error_503_rate_pct"],
            "db_pool_max": state["db_pool_max_connections"],
            "deploy": state["deploy_version"],
        },
        "slo_recovered": not metrics["slo_breached"],
        "audit_event_count": len(audit_events),
        "audit_events": audit_events,
    }

    json_path = REPORTS_DIR / f"incident_{incident_id}_timeline.json"
    md_path = REPORTS_DIR / f"incident_{incident_id}_timeline.md"
    json_path.write_text(json.dumps(timeline, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        f"# Incident Postmortem — {incident_id} ({metrics['severity']})",
        "",
        f"- **Service:** `{metrics['service']}`",
        f"- **Final Status:** `{metrics['status']}`",
        f"- **Root Cause:** `PG_POOL_EXHAUSTED` (leaked idle transactions after `v2.14.3`)",
        f"- **MTTD / MTTR:** `{timeline['mttd_seconds']}s` / `{timeline['mttr_seconds']}s`",
        f"- **SLO Recovery:** p99 `4820ms -> {metrics['p99_latency_ms']}ms` | 503 `34.8% -> {metrics['error_503_rate_pct']}%`",
        f"- **Applied Runbooks:** `{', '.join(state['applied_runbooks']) or 'None'}`",
        f"- **Audit Trail Entries:** `{len(audit_events)}`",
    ]
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    _log_trace("publish_incident_timeline", "PUBLISHED", f"{json_path.name} + {md_path.name} (MTTR {timeline['mttr_seconds']}s)")
    return {
        "published": True,
        "incident_id": incident_id,
        "final_status": metrics["status"],
        "mttd_seconds": timeline["mttd_seconds"],
        "mttr_seconds": timeline["mttr_seconds"],
        "json_report": str(json_path),
        "markdown_report": str(md_path),
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
