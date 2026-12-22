"""CLI Demonstration: Short-Term Session Restart, Long-Term SQLite & Semantic Recall."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from src.memory_agent import PersistentMemoryAgent
from src.memory_store import MemoryStore

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "agent_memory.db"
BASE_TIME = datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc)
RESTART_TIME = datetime(2026, 12, 22, 14, 0, 0, tzinfo=timezone.utc)


def seed_demo_database(db_path: Path) -> dict[str, object]:
    if db_path.exists():
        db_path.unlink()

    # --- PROCESS 1: Session 1 (Teaching preferences, architecture, incident & policy) ---
    store_p1 = MemoryStore(db_path)
    agent_p1 = PersistentMemoryAgent(store_p1, user_id="maya_dev")
    s1 = agent_p1.open_session("sess-001", title="Billing Architecture Onboarding", now=BASE_TIME)

    store_p1.append_turn(
        "sess-001", "maya_dev", "user",
        "We run the billing service on PostgreSQL 16 with pgvector and deploy on Kubernetes.",
        now=BASE_TIME,
    )
    store_p1.append_turn(
        "sess-001", "maya_dev", "assistant",
        "Saved your billing stack and Kubernetes deployment target to long-term SQLite memory.",
        now=BASE_TIME,
    )

    seeded_keys = [
        agent_p1.remember(
            "billing_db", "fact",
            "Billing service uses PostgreSQL 16 with pgvector on port 5432.",
            importance=0.92, confidence=0.98, now=BASE_TIME,
        ),
        agent_p1.remember(
            "deploy_target", "fact",
            "Production workloads deploy to Kubernetes cluster eu-west-2 via Helm.",
            importance=0.88, confidence=0.95, now=BASE_TIME,
        ),
        agent_p1.remember(
            "response_style", "preference",
            "Give detailed step-by-step paragraphs before showing code.",
            importance=0.85, confidence=0.95, now=BASE_TIME,
        ),
        agent_p1.remember(
            "incident_pool_exhaustion", "episode",
            "Dec 12 outage: connection pool hit max_connections 100 during Stripe webhook spike; fixed with PgBouncer.",
            importance=0.95, confidence=0.98, now=BASE_TIME,
        ),
        agent_p1.remember(
            "prod_guardrail", "policy",
            "Never run destructive SQL DROP or DELETE on production without human approval.",
            importance=1.00, confidence=1.00, now=BASE_TIME,
        ),
        agent_p1.remember(
            "temp_standup_note", "episode",
            "Temporary reminder: review staging cache warm-up before Friday standup.",
            importance=0.45, confidence=0.90, ttl_days=1, now=BASE_TIME,
        ),
    ]

    # Seed another user to prove strict user isolation
    other_agent = PersistentMemoryAgent(store_p1, user_id="alex_ops")
    other_agent.remember(
        "billing_db", "fact",
        "Alex sandbox uses DuckDB in-memory analytics for local experiments.",
        importance=0.80, confidence=0.95, now=BASE_TIME,
    )

    return {"session_1": s1, "seeded_count": len(seeded_keys)}


def run_full_demo(db_path: Path) -> None:
    print("=" * 78)
    print("LESSON 18: 3-TIER PERSISTENT AGENT MEMORY ENGINE (SQLITE + SEMANTIC)")
    print("=" * 78)

    seed_info = seed_demo_database(db_path)
    print(f"\n[PHASE 1 — PROCESS 1] Opened {seed_info['session_1']['session_id']} "
          f"(resumed={seed_info['session_1']['resumed']})")
    print(f"  Stored 2 short-term session turns + {seed_info['seeded_count']} long-term memories for maya_dev")
    print("  Stored 1 isolated memory for alex_ops (tenant isolation check)")

    # --- SIMULATED PROCESS RESTART (Fresh MemoryStore + Fresh Agent) ---
    print("\n" + "-" * 78)
    print("[PHASE 2 — PROCESS RESTART] New Python process loading data/agent_memory.db")
    print("-" * 78)

    store_p2 = MemoryStore(db_path)
    agent_p2 = PersistentMemoryAgent(store_p2, user_id="maya_dev")

    resumed = agent_p2.open_session("sess-001", now=RESTART_TIME)
    turns = store_p2.get_session_turns("sess-001")
    print(f"  Short-Term Resume: {resumed['session_id']} | resumed={resumed['resumed']} | "
          f"persisted_turns={len(turns)}")

    # Preference update (supersedes old response_style without duplicate contradiction)
    upd = agent_p2.remember(
        "response_style", "preference",
        "Prefer concise bullet points with runnable Python code first.",
        importance=0.90, confidence=0.99, now=RESTART_TIME,
    )
    print(f"  Conflict Resolution: key=response_style -> action={upd['action']} "
          f"(superseded={upd['superseded_id']})")

    # Brand new session_id: sess-002 querying long-term semantic memory
    agent_p2.open_session("sess-002", title="Post-Restart Production Audit", now=RESTART_TIME)
    query = "database stack and deployment target for billing"
    turn_res = agent_p2.handle_turn("sess-002", query, top_k=3, now=RESTART_TIME)

    print(f"\n[PHASE 3 — SEMANTIC + HYBRID RECALL] Session: sess-002 | Query: '{query}'")
    print(f"  Hybrid Formula: 0.60 * Semantic + 0.25 * Importance + 0.15 * Recency")
    print(f"  Active hits: {turn_res['recalled_count']} | Recall latency: {turn_res['latency_ms']:.2f} ms")
    print(f"  {'KEY':<24} {'TYPE':<10} {'SEM':>7} {'IMP':>7} {'REC':>7} {'HYBRID':>8}")
    print("  " + "-" * 69)
    for h in turn_res["hits"]:
        print(
            f"  {h.memory.memory_key:<24} {h.memory.memory_type:<10} "
            f"{h.semantic_score:>7.4f} {h.importance_score:>7.4f} "
            f"{h.recency_score:>7.4f} {h.hybrid_score:>8.4f}"
        )

    stats = store_p2.get_stats(user_id="maya_dev")
    print("\n[SQLITE MEMORY STATS — user=maya_dev]")
    print(
        f"  Sessions: {stats['sessions']} | Session Turns: {stats['turns']} | "
        f"Active Memories: {stats['active_memories']} | Superseded: {stats['superseded_memories']} | "
        f"Expired (TTL): {stats['expired_memories']} | Audit Events: {stats['audit_events']}"
    )
    print(f"  Active By Type: {stats['by_type']}")


def run_search_cli(db_path: Path, query: str, user_id: str) -> None:
    if not db_path.exists():
        seed_demo_database(db_path)
    store = MemoryStore(db_path)
    agent = PersistentMemoryAgent(store, user_id=user_id)
    hits, latency_ms = agent.recall(query, top_k=4, now=RESTART_TIME)
    print(f"Semantic Recall for user={user_id} | query='{query}' | latency={latency_ms:.2f} ms")
    if not hits:
        print("  (no active memories matched above min_semantic=0.08)")
        return
    print(f"  {'KEY':<24} {'TYPE':<10} {'SEM':>7} {'IMP':>7} {'REC':>7} {'HYBRID':>8}  CONTENT")
    print("  " + "-" * 96)
    for h in hits:
        print(
            f"  {h.memory.memory_key:<24} {h.memory.memory_type:<10} "
            f"{h.semantic_score:>7.4f} {h.importance_score:>7.4f} "
            f"{h.recency_score:>7.4f} {h.hybrid_score:>8.4f}  {h.memory.content}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Persistent Agent Memory Engine CLI")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to SQLite database")
    parser.add_argument("--user", default="maya_dev", help="User ID for search/inspect")
    parser.add_argument("--search", type=str, default=None, help="Run semantic search query")
    parser.add_argument("--inspect", action="store_true", help="Inspect SQLite stats and audit log")
    args = parser.parse_args()

    if args.search:
        run_search_cli(args.db, args.search, args.user)
    elif args.inspect:
        store = MemoryStore(args.db)
        print("STATS:", store.get_stats(user_id=args.user))
        print("RECENT AUDIT:")
        for ev in store.get_audit_log(user_id=args.user, limit=8):
            print(f"  #{ev['audit_id']} [{ev['action']}] {ev['memory_key']} -> {ev['new_content']}")
    else:
        run_full_demo(args.db)


if __name__ == "__main__":
    main()
