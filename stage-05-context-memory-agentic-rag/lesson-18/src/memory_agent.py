"""Memory-Aware Agent Loop combining Short-Term Session State + Long-Term Semantic Recall."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from src.memory_store import MemoryStore
from src.semantic_index import LocalSemanticIndex, RecallResult


class PersistentMemoryAgent:
    """Agent that persists session turns and retrieves ranked long-term memories across restarts."""

    def __init__(self, store: MemoryStore, user_id: str) -> None:
        self.store = store
        self.user_id = user_id
        self.index = LocalSemanticIndex()

    def open_session(
        self, session_id: str, title: str = "", now: datetime | None = None
    ) -> dict[str, Any]:
        return self.store.create_or_resume_session(
            session_id=session_id, user_id=self.user_id, title=title, now=now
        )

    def remember(
        self,
        memory_key: str,
        memory_type: str,
        content: str,
        importance: float = 0.80,
        confidence: float = 0.95,
        ttl_days: int | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        return self.store.upsert_memory(
            user_id=self.user_id,
            memory_key=memory_key,
            memory_type=memory_type,
            content=content,
            importance=importance,
            confidence=confidence,
            ttl_days=ttl_days,
            now=now,
        )

    def recall(
        self,
        query: str,
        top_k: int = 4,
        min_semantic: float = 0.08,
        now: datetime | None = None,
    ) -> tuple[list[RecallResult], float]:
        active = self.store.get_active_memories(self.user_id, now=now)
        hits, latency_ms = self.index.search(
            query=query, memories=active, top_k=top_k, min_semantic=min_semantic, now=now
        )
        self.store.record_access([h.memory.memory_id for h in hits])
        return hits, latency_ms

    def handle_turn(
        self,
        session_id: str,
        user_message: str,
        top_k: int = 3,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        self.open_session(session_id=session_id, now=now)
        self.store.append_turn(session_id, self.user_id, "user", user_message, now=now)

        hits, latency_ms = self.recall(user_message, top_k=top_k, now=now)
        history = self.store.get_session_turns(session_id, limit=10)

        if hits:
            grounded = "; ".join(
                f"[{h.memory.memory_type}] {h.memory.content}" for h in hits
            )
            reply = f"Grounded with {len(hits)} long-term memories: {grounded}"
        else:
            reply = "No matching long-term memories found; answering from active session state only."

        self.store.append_turn(session_id, self.user_id, "assistant", reply, now=now)
        return {
            "session_id": session_id,
            "history_turns": len(history) + 1,
            "recalled_count": len(hits),
            "latency_ms": latency_ms,
            "hits": hits,
            "reply": reply,
        }
