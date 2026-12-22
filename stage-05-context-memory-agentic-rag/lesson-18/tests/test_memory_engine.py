"""Unit tests for the 3-Tier Persistent Agent Memory Engine and Memory Studio API."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from src.memory_agent import PersistentMemoryAgent
from src.memory_store import MemoryStore
import ui.memory_studio as studio


T0 = datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc)
T1 = T0 + timedelta(days=2)


def test_short_term_session_persists_across_restart(tmp_path: Path) -> None:
    db = tmp_path / "memory.db"
    store1 = MemoryStore(db)
    s1 = store1.create_or_resume_session("sess-100", "maya_dev", title="Debug Run", now=T0)
    assert s1["resumed"] is False
    store1.append_turn("sess-100", "maya_dev", "user", "Check billing timeout", now=T0)
    store1.append_turn("sess-100", "maya_dev", "assistant", "Inspecting pool metrics", now=T0)

    store2 = MemoryStore(db)
    resumed = store2.create_or_resume_session("sess-100", "maya_dev", now=T1)
    assert resumed["resumed"] is True
    assert resumed["turn_count"] == 2
    turns = store2.get_session_turns("sess-100")
    assert [t["role"] for t in turns] == ["user", "assistant"]


def test_long_term_memory_survives_restart(tmp_path: Path) -> None:
    db = tmp_path / "memory.db"
    agent1 = PersistentMemoryAgent(MemoryStore(db), user_id="maya_dev")
    agent1.remember("billing_db", "fact", "Billing runs on PostgreSQL 16 with pgvector.", now=T0)

    agent2 = PersistentMemoryAgent(MemoryStore(db), user_id="maya_dev")
    hits, latency_ms = agent2.recall("database stack for billing", top_k=3, now=T1)
    assert latency_ms >= 0.0
    assert len(hits) == 1
    assert hits[0].memory.memory_key == "billing_db"
    assert hits[0].semantic_score > 0.15


def test_semantic_hybrid_ranking_and_relevance_threshold(tmp_path: Path) -> None:
    db = tmp_path / "memory.db"
    agent = PersistentMemoryAgent(MemoryStore(db), user_id="maya_dev")
    agent.remember("billing_db", "fact", "Billing uses PostgreSQL 16 with pgvector.", importance=0.92, now=T0)
    agent.remember("deploy_target", "fact", "Workloads deploy to Kubernetes cluster eu-west-2.", importance=0.88, now=T0)
    agent.remember("lunch_spot", "preference", "Prefers ramen near the downtown train station.", importance=0.40, now=T0)

    hits, _ = agent.recall("postgresql database billing", top_k=3, now=T1)
    keys = [h.memory.memory_key for h in hits]
    assert keys[0] == "billing_db"
    assert "lunch_spot" not in keys


def test_preference_update_supersedes_without_duplication(tmp_path: Path) -> None:
    db = tmp_path / "memory.db"
    store = MemoryStore(db)
    agent = PersistentMemoryAgent(store, user_id="maya_dev")

    r1 = agent.remember("response_style", "preference", "Write long essays.", now=T0)
    r2 = agent.remember("response_style", "preference", "Use concise bullets with code first.", now=T1)

    assert r1["action"] == "CREATED"
    assert r2["action"] == "SUPERSEDED"
    assert r2["superseded_id"] == r1["memory_id"]

    active = store.get_active_memories("maya_dev", now=T1)
    assert len(active) == 1
    assert "concise bullets" in active[0].content
    stats = store.get_stats("maya_dev")
    assert stats["superseded_memories"] == 1


def test_forget_and_ttl_expiration_excluded_from_recall(tmp_path: Path) -> None:
    db = tmp_path / "memory.db"
    store = MemoryStore(db)
    agent = PersistentMemoryAgent(store, user_id="maya_dev")

    agent.remember("temp_note", "episode", "Temporary staging cache note.", ttl_days=1, now=T0)
    m_keep = agent.remember("prod_policy", "policy", "Never drop production tables without approval.", now=T0)

    active = store.get_active_memories("maya_dev", now=T1)
    assert [m.memory_key for m in active] == ["prod_policy"]
    assert store.get_stats("maya_dev")["expired_memories"] == 1

    assert store.forget_memory(m_keep["memory_id"], reason="policy_retired", now=T1) is True
    assert store.get_active_memories("maya_dev", now=T1) == []
    assert store.get_stats("maya_dev")["forgotten_memories"] == 1


def test_user_isolation_prevents_cross_user_leakage(tmp_path: Path) -> None:
    db = tmp_path / "memory.db"
    store = MemoryStore(db)
    maya = PersistentMemoryAgent(store, user_id="maya_dev")
    alex = PersistentMemoryAgent(store, user_id="alex_ops")

    maya.remember("billing_db", "fact", "Maya uses PostgreSQL 16 for billing.", now=T0)
    alex.remember("billing_db", "fact", "Alex uses DuckDB for sandbox analytics.", now=T0)

    maya_hits, _ = maya.recall("billing database", top_k=5, now=T1)
    alex_hits, _ = alex.recall("billing database", top_k=5, now=T1)
    assert all(h.memory.user_id == "maya_dev" for h in maya_hits)
    assert all(h.memory.user_id == "alex_ops" for h in alex_hits)


def test_memory_studio_api_endpoints(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(studio, "DB_PATH", tmp_path / "studio.db")
    client = TestClient(studio.app)

    res_stats = client.get("/api/stats?user_id=maya_dev")
    assert res_stats.status_code == 200
    assert res_stats.json()["stats"]["active_memories"] == 5

    res_search = client.post("/api/search", json={"query": "database billing", "user_id": "maya_dev"})
    assert res_search.status_code == 200
    assert res_search.json()["count"] >= 1

    res_write = client.post(
        "/api/memories",
        json={
            "user_id": "maya_dev",
            "memory_key": "deploy_target",
            "memory_type": "fact",
            "content": "Deploy to Kubernetes eu-west-2 with ArgoCD.",
            "importance": 0.92,
        },
    )
    assert res_write.status_code == 200
    assert res_write.json()["action"] == "SUPERSEDED"
