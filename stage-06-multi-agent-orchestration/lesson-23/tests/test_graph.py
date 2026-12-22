"""Pytest suite for Lesson 23: LangGraph reducers, cycles, SQLite checkpointing & time-travel."""

from pathlib import Path

from src.graph import (
    approve_and_resume,
    build_incident_graph,
    fork_from_checkpoint,
    list_checkpoints,
)
from src.state import make_initial_state


def test_state_reducers_append_without_clobbering(tmp_path: Path):
    graph, conn = build_incident_graph(db_path=tmp_path / "ckpt.db", interrupt_for_approval=False)
    try:
        cfg = {"configurable": {"thread_id": "t-reducers"}}
        result = graph.invoke(make_initial_state(), cfg)
        assert len(result["evidence"]) == 5
        assert len(result["audit_log"]) == 7
        assert result["audit_log"][0].startswith("intake:")
        assert result["audit_log"][-1].startswith("verify:")
    finally:
        conn.close()


def test_conditional_edge_triggers_deep_probe_cycle(tmp_path: Path):
    graph, conn = build_incident_graph(db_path=tmp_path / "ckpt.db", interrupt_for_approval=False)
    try:
        cfg = {"configurable": {"thread_id": "t-cycle"}}
        result = graph.invoke(make_initial_state(), cfg)
        assert result["attempts"] == 2
        assert result["confidence"] == 0.94
        assert any("LOCK_WAIT_TIMEOUT" in e for e in result["evidence"])
        assert result["status"] == "RESOLVED"
    finally:
        conn.close()


def test_interrupt_before_pauses_and_persists_to_sqlite(tmp_path: Path):
    db = tmp_path / "ckpt.db"
    graph, conn = build_incident_graph(db_path=db, interrupt_for_approval=True)
    try:
        cfg = {"configurable": {"thread_id": "t-pause"}}
        paused = graph.invoke(make_initial_state(), cfg)
        snap = graph.get_state(cfg)
        assert db.exists()
        assert list(snap.next) == ["execute_remediation"]
        assert paused["status"] == "READY_FOR_APPROVAL"
        assert paused["human_approved"] is False
    finally:
        conn.close()


def test_cold_restart_resumes_from_sqlite_checkpoint(tmp_path: Path):
    db = tmp_path / "ckpt.db"
    g1, c1 = build_incident_graph(db_path=db, interrupt_for_approval=True)
    cfg = {"configurable": {"thread_id": "t-restart"}}
    g1.invoke(make_initial_state(), cfg)
    c1.close()

    g2, c2 = build_incident_graph(db_path=db, interrupt_for_approval=True)
    try:
        restored = g2.get_state(cfg)
        assert list(restored.next) == ["execute_remediation"]
        final = approve_and_resume(g2, thread_id="t-restart")
        assert final["status"] == "RESOLVED"
        assert final["human_approved"] is True
        assert any("APPROVED by emmanuel.corels" in a for a in final["audit_log"])
    finally:
        c2.close()


def test_time_travel_history_lists_all_steps(tmp_path: Path):
    db = tmp_path / "ckpt.db"
    graph, conn = build_incident_graph(db_path=db, interrupt_for_approval=True)
    try:
        cfg = {"configurable": {"thread_id": "t-hist"}}
        graph.invoke(make_initial_state(), cfg)
        approve_and_resume(graph, thread_id="t-hist")
        history = list_checkpoints(graph, "t-hist")
        assert len(history) >= 8
        assert history[-1]["status"] == "RESOLVED"
    finally:
        conn.close()


def test_time_travel_fork_runs_alternate_strategy(tmp_path: Path):
    db = tmp_path / "ckpt.db"
    graph, conn = build_incident_graph(db_path=db, interrupt_for_approval=True)
    try:
        cfg = {"configurable": {"thread_id": "t-fork"}}
        graph.invoke(make_initial_state(), cfg)
        approve_and_resume(graph, thread_id="t-fork")
        history = list_checkpoints(graph, "t-fork")
        pre_exec = [r for r in history if r["next"] == ["execute_remediation"] and not r["human_approved"]][0]
        _, forked = fork_from_checkpoint(
            graph,
            thread_id="t-fork",
            checkpoint_id=pre_exec["checkpoint_id"],
            new_strategy="canary_patch",
        )
        assert forked["strategy"] == "canary_patch"
        assert forked["status"] == "RESOLVED"
        assert "p99=142ms" in forked["evidence"][-1]
    finally:
        conn.close()


def test_max_attempts_guardrail_escalates_cleanly(tmp_path: Path):
    graph, conn = build_incident_graph(db_path=tmp_path / "ckpt.db", interrupt_for_approval=False)
    try:
        cfg = {"configurable": {"thread_id": "t-escalate"}}
        result = graph.invoke(make_initial_state(max_attempts=1), cfg)
        assert result["attempts"] == 1
        assert result["confidence"] == 0.62
        assert result["status"] == "ESCALATED"
    finally:
        conn.close()
