"""Deterministic LangGraph nodes for incident triage, deep probing, and remediation."""

from __future__ import annotations

from src.state import IncidentState

SURFACE_TELEMETRY: dict[str, list[str]] = {
    "checkout-api": [
        "cpu_utilization=94.2% across 6 pods",
        "db_pool_wait_ms=1840ms | error_rate=18.4%",
    ],
    "search-indexer": [
        "queue_lag=14500 msgs on shard-3",
        "worker_memory=78.5% | error_rate=1.2%",
    ],
}

DEEP_PROBES: dict[str, list[str]] = {
    "checkout-api": [
        "trace_id=tr-8891: LOCK_WAIT_TIMEOUT on orders_idx_v4 (v4.18 migration)",
        "pg_stat_activity: 47 blocked checkout writes waiting on DDL lock",
    ],
    "search-indexer": [
        "shard-3 consumer offset stalled at partition 7",
        "gc_pause_ms=920ms after bulk reindex batch",
    ],
}

REMEDIATION_PLANS: dict[str, str] = {
    "safe_rollback": "Rollback checkout-api to v4.17 and drop orders_idx_v4 DDL lock",
    "canary_patch": "Apply online CONCURRENT index patch on 10% canary pool",
}

VERIFY_SLOS: dict[str, str] = {
    "safe_rollback": "p99=118ms | error_rate=0.04% | 0 blocked writes",
    "canary_patch": "p99=142ms | error_rate=0.12% | canary healthy",
}


def intake_node(state: IncidentState) -> dict:
    """Validate incoming alert metadata and record the initial audit entry."""
    return {
        "status": "INTAKE_DONE",
        "audit_log": [
            f"intake: registered {state['incident_id']} ({state['service']}, {state['severity']})"
        ],
    }


def enrich_telemetry_node(state: IncidentState) -> dict:
    """Collect surface metrics and append them via the evidence reducer."""
    metrics = SURFACE_TELEMETRY.get(
        state["service"],
        ["cpu_utilization=81.0%", "error_rate=4.5%"],
    )
    return {
        "evidence": metrics,
        "status": "ENRICHED",
        "audit_log": [
            f"enrich_telemetry: appended {len(metrics)} surface metrics"
        ],
    }


def diagnose_node(state: IncidentState) -> dict:
    """Score root-cause confidence from accumulated evidence and propose a plan."""
    next_attempt = state["attempts"] + 1
    has_deep_probe = any("trace_id=" in item or "offset stalled" in item for item in state["evidence"])
    strategy = state.get("strategy", "safe_rollback")

    if not has_deep_probe:
        confidence = 0.62
        diagnosis = "Elevated DB pool wait; root cause unconfirmed (needs deep probe)"
        plan = ""
        status = "NEEDS_DEEP_PROBE"
    else:
        confidence = 0.94
        diagnosis = "Unindexed v4.18 migration lock on orders_idx_v4 blocking 47 writes"
        plan = REMEDIATION_PLANS.get(strategy, REMEDIATION_PLANS["safe_rollback"])
        status = "READY_FOR_APPROVAL"

    return {
        "attempts": next_attempt,
        "confidence": confidence,
        "diagnosis": diagnosis,
        "remediation_plan": plan,
        "status": status,
        "audit_log": [
            f"diagnose(attempt={next_attempt}): confidence={confidence:.2f} -> {status}"
        ],
    }


def deep_probe_node(state: IncidentState) -> dict:
    """Run lock-wait and trace diagnostics when initial confidence is below 0.85."""
    probes = DEEP_PROBES.get(
        state["service"],
        ["trace_id=tr-0001: elevated lock wait confirmed"],
    )
    return {
        "evidence": probes,
        "status": "DEEP_PROBED",
        "audit_log": [
            f"deep_probe: appended {len(probes)} lock-wait trace findings"
        ],
    }


def execute_remediation_node(state: IncidentState) -> dict:
    """Execute the approved remediation strategy after the checkpoint approval gate."""
    strategy = state.get("strategy", "safe_rollback")
    plan = REMEDIATION_PLANS.get(strategy, state["remediation_plan"])
    duration_s = "4.2s" if strategy == "safe_rollback" else "6.8s"
    return {
        "remediation_plan": plan,
        "status": "REMEDIATED",
        "audit_log": [
            f"execute_remediation: ran {strategy} in {duration_s} (approved={state['human_approved']})"
        ],
    }


def verify_node(state: IncidentState) -> dict:
    """Verify post-remediation SLOs and mark the incident RESOLVED."""
    strategy = state.get("strategy", "safe_rollback")
    slo = VERIFY_SLOS.get(strategy, "p99=125ms | error_rate=0.05%")
    return {
        "evidence": [f"post_verify({strategy}): {slo}"],
        "status": "RESOLVED",
        "audit_log": [
            f"verify: SLOs green ({slo}) -> RESOLVED"
        ],
    }


def escalate_node(state: IncidentState) -> dict:
    """Escalate safely to an on-call engineer if max_attempts is exhausted."""
    return {
        "status": "ESCALATED",
        "audit_log": [
            f"escalate: max_attempts={state['max_attempts']} reached at confidence={state['confidence']:.2f}"
        ],
    }
