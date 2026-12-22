"""CLI demonstration of LangGraph reducers, conditional cycles, SQLite checkpointing & time-travel."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.graph import (
    approve_and_resume,
    build_incident_graph,
    fork_from_checkpoint,
    list_checkpoints,
)
from src.state import make_initial_state

DEFAULT_DB = Path("data/checkpoints.db")
DEFAULT_THREAD = "inc-4023-prod"


def run_checkpoint_demo(db_path: Path = DEFAULT_DB, thread_id: str = DEFAULT_THREAD) -> None:
    if db_path.exists():
        db_path.unlink()

    print("=== PHASE 1: Run StateGraph until Human Approval Interrupt ===")
    graph, conn = build_incident_graph(db_path=db_path, interrupt_for_approval=True)
    config = {"configurable": {"thread_id": thread_id}}
    initial = make_initial_state()

    paused = graph.invoke(initial, config)
    snap = graph.get_state(config)
    print(f"Thread ID     : {thread_id}")
    print(f"Status        : {paused['status']}")
    print(f"Paused Before : {list(snap.next)}")
    print(f"Attempts      : {paused['attempts']} | Confidence: {paused['confidence']:.2f}")
    print(f"Evidence ({len(paused['evidence'])} items accumulated via operator.add):")
    for idx, ev in enumerate(paused["evidence"], 1):
        print(f"  {idx}. {ev}")
    print(f"Audit Log ({len(paused['audit_log'])} entries):")
    for idx, entry in enumerate(paused["audit_log"], 1):
        print(f"  {idx}. {entry}")
    conn.close()

    print("\n=== PHASE 2: Simulated Crash & Cold Restart from SQLite ===")
    fresh_graph, fresh_conn = build_incident_graph(db_path=db_path, interrupt_for_approval=True)
    restored = fresh_graph.get_state(config)
    print(f"Restored from : {db_path} (checkpoint={restored.config['configurable']['checkpoint_id'][-8:]})")
    print(f"Next Node     : {list(restored.next)} | Approved: {restored.values['human_approved']}")

    final_state = approve_and_resume(fresh_graph, thread_id=thread_id)
    print(f"Final Status  : {final_state['status']}")
    print(f"Strategy      : {final_state['strategy']}")
    print(f"Total Evidence: {len(final_state['evidence'])} | Total Audit Entries: {len(final_state['audit_log'])}")
    print(f"Latest Audit  : {final_state['audit_log'][-1]}")
    fresh_conn.close()


def run_time_travel_demo(db_path: Path = DEFAULT_DB, thread_id: str = DEFAULT_THREAD) -> None:
    if not db_path.exists():
        run_checkpoint_demo(db_path=db_path, thread_id=thread_id)

    graph, conn = build_incident_graph(db_path=db_path, interrupt_for_approval=True)
    history = list_checkpoints(graph, thread_id)
    print("=== SQLite Checkpoint Timeline (get_state_history) ===")
    for row in history:
        print(
            f"  step={row['step']:>2} | id={row['checkpoint_id'][-8:]} | next={str(row['next']):<24} "
            f"| conf={row['confidence']:.2f} | status={row['status']} | audit={row['audit_count']}"
        )

    pre_exec = [r for r in history if r["next"] == ["execute_remediation"] and not r["human_approved"]][0]
    print(f"\n=== Time-Travel Fork from step={pre_exec['step']} (id={pre_exec['checkpoint_id'][-8:]}) ===")
    fork_cfg, forked = fork_from_checkpoint(
        graph,
        thread_id=thread_id,
        checkpoint_id=pre_exec["checkpoint_id"],
        new_strategy="canary_patch",
    )
    print(f"Forked Ckpt   : {fork_cfg['configurable']['checkpoint_id'][-8:]}")
    print(f"Fork Strategy : {forked['strategy']}")
    print(f"Fork Status   : {forked['status']}")
    print(f"Fork SLO      : {forked['evidence'][-1]}")
    print(f"Total History : {len(list_checkpoints(graph, thread_id))} checkpoints preserved in SQLite")
    conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="LangGraph Stateful Agent CLI Demo")
    parser.add_argument("--time-travel", action="store_true", help="Inspect checkpoints and fork an alternate strategy")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="SQLite checkpoint database path")
    parser.add_argument("--thread", default=DEFAULT_THREAD, help="LangGraph thread_id")
    args = parser.parse_args()

    if args.time_travel:
        run_time_travel_demo(db_path=Path(args.db), thread_id=args.thread)
    else:
        run_checkpoint_demo(db_path=Path(args.db), thread_id=args.thread)


if __name__ == "__main__":
    main()
