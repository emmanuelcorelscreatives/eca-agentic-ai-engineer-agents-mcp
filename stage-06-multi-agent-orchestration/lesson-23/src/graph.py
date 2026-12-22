"""LangGraph StateGraph topology, conditional routing, SQLite checkpointing & time-travel."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Literal

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from src.nodes import (
    REMEDIATION_PLANS,
    deep_probe_node,
    diagnose_node,
    enrich_telemetry_node,
    escalate_node,
    execute_remediation_node,
    intake_node,
    verify_node,
)
from src.state import IncidentState

CONFIDENCE_THRESHOLD = 0.85


def route_after_diagnosis(
    state: IncidentState,
) -> Literal["deep_probe", "execute_remediation", "escalate"]:
    """Conditional edge: loop to deep_probe if confidence < 0.85 and budget remains."""
    if state["confidence"] >= CONFIDENCE_THRESHOLD:
        return "execute_remediation"
    if state["attempts"] < state["max_attempts"]:
        return "deep_probe"
    return "escalate"


def build_incident_graph(
    db_path: str | Path = "data/checkpoints.db",
    interrupt_for_approval: bool = True,
):
    """Compile the Stateful Incident Graph backed by a real SQLite checkpointer."""
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_file), check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    checkpointer.setup()

    builder = StateGraph(IncidentState)
    builder.add_node("intake", intake_node)
    builder.add_node("enrich_telemetry", enrich_telemetry_node)
    builder.add_node("diagnose", diagnose_node)
    builder.add_node("deep_probe", deep_probe_node)
    builder.add_node("execute_remediation", execute_remediation_node)
    builder.add_node("verify", verify_node)
    builder.add_node("escalate", escalate_node)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "enrich_telemetry")
    builder.add_edge("enrich_telemetry", "diagnose")
    builder.add_conditional_edges(
        "diagnose",
        route_after_diagnosis,
        {
            "deep_probe": "deep_probe",
            "execute_remediation": "execute_remediation",
            "escalate": "escalate",
        },
    )
    builder.add_edge("deep_probe", "diagnose")
    builder.add_edge("execute_remediation", "verify")
    builder.add_edge("verify", END)
    builder.add_edge("escalate", END)

    interrupt_before = ["execute_remediation"] if interrupt_for_approval else []
    graph = builder.compile(
        checkpointer=checkpointer,
        interrupt_before=interrupt_before,
    )
    return graph, conn


def list_checkpoints(graph, thread_id: str) -> list[dict]:
    """Return all saved SQLite checkpoints for a thread ordered oldest -> newest."""
    config = {"configurable": {"thread_id": thread_id}}
    history = list(graph.get_state_history(config))
    history.reverse()
    rows = []
    for snap in history:
        vals = snap.values or {}
        rows.append({
            "step": snap.metadata.get("step", -1) if snap.metadata else -1,
            "checkpoint_id": snap.config["configurable"]["checkpoint_id"],
            "next": list(snap.next),
            "status": vals.get("status", "INIT"),
            "attempts": vals.get("attempts", 0),
            "confidence": vals.get("confidence", 0.0),
            "strategy": vals.get("strategy", ""),
            "human_approved": vals.get("human_approved", False),
            "evidence_count": len(vals.get("evidence", [])),
            "audit_count": len(vals.get("audit_log", [])),
        })
    return rows


def approve_and_resume(graph, thread_id: str, approver: str = "emmanuel.corels") -> IncidentState:
    """Record human approval into the paused checkpoint and resume execution."""
    config = {"configurable": {"thread_id": thread_id}}
    graph.update_state(
        config,
        {
            "human_approved": True,
            "audit_log": [f"approval_gate: APPROVED by {approver}"],
        },
    )
    return graph.invoke(None, config)


def fork_from_checkpoint(
    graph,
    thread_id: str,
    checkpoint_id: str,
    new_strategy: str = "canary_patch",
    approver: str = "emmanuel.corels",
) -> tuple[dict, IncidentState]:
    """Time-travel to an earlier checkpoint, fork with a new strategy, and execute."""
    target_config = {
        "configurable": {
            "thread_id": thread_id,
            "checkpoint_ns": "",
            "checkpoint_id": checkpoint_id,
        }
    }
    plan = REMEDIATION_PLANS.get(new_strategy, REMEDIATION_PLANS["canary_patch"])
    fork_config = graph.update_state(
        target_config,
        {
            "strategy": new_strategy,
            "remediation_plan": plan,
            "human_approved": True,
            "audit_log": [
                f"time_travel: forked from {checkpoint_id[-8:]} with strategy={new_strategy} (by {approver})"
            ],
        },
        as_node="diagnose",
    )
    result = graph.invoke(None, fork_config)
    return fork_config, result
