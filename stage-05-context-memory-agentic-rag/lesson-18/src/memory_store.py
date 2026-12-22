"""Tier 1 & Tier 2: Persistent SQLite Short-Term Session State and Long-Term Memory Store."""

from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


@dataclass
class MemoryRecord:
    memory_id: str
    user_id: str
    memory_key: str
    memory_type: str
    content: str
    importance: float
    confidence: float
    access_count: int
    ttl_days: int | None
    status: str
    created_at: str
    updated_at: str
    expires_at: str | None


class MemoryStore:
    """SQLite-backed store for short-term session turns and long-term typed memories."""

    VALID_TYPES = {"fact", "preference", "episode", "policy"}

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS session_turns (
                    turn_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    token_estimate INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS memories (
                    memory_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    memory_key TEXT NOT NULL,
                    memory_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    importance REAL NOT NULL,
                    confidence REAL NOT NULL,
                    access_count INTEGER NOT NULL DEFAULT 0,
                    ttl_days INTEGER,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    expires_at TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_memories_user_status
                    ON memories(user_id, status);

                CREATE INDEX IF NOT EXISTS idx_memories_user_key
                    ON memories(user_id, memory_key, status);

                CREATE TABLE IF NOT EXISTS memory_audit (
                    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    memory_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    memory_key TEXT NOT NULL,
                    action TEXT NOT NULL,
                    old_content TEXT,
                    new_content TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )

    # ---- Tier 1: Short-Term Session State ----

    def create_or_resume_session(
        self, session_id: str, user_id: str, title: str = "", now: datetime | None = None
    ) -> dict[str, Any]:
        ts = iso_utc(now or utc_now())
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO sessions(session_id, user_id, title, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (session_id, user_id, title or session_id, ts, ts),
                )
                return {
                    "session_id": session_id,
                    "user_id": user_id,
                    "title": title or session_id,
                    "resumed": False,
                    "turn_count": 0,
                }
            turn_count = conn.execute(
                "SELECT COUNT(*) FROM session_turns WHERE session_id = ?", (session_id,)
            ).fetchone()[0]
            return {
                "session_id": row["session_id"],
                "user_id": row["user_id"],
                "title": row["title"],
                "resumed": True,
                "turn_count": int(turn_count),
            }

    def append_turn(
        self,
        session_id: str,
        user_id: str,
        role: str,
        content: str,
        now: datetime | None = None,
    ) -> int:
        ts = iso_utc(now or utc_now())
        token_est = max(1, len(content.split()) * 4 // 3)
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO session_turns(session_id, user_id, role, content, token_estimate, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (session_id, user_id, role, content, token_est, ts),
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
                (ts, session_id),
            )
            return int(cur.lastrowid)

    def get_session_turns(self, session_id: str, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT turn_id, session_id, user_id, role, content, token_estimate, created_at "
                "FROM session_turns WHERE session_id = ? ORDER BY turn_id ASC LIMIT ?",
                (session_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_sessions(self, user_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if user_id:
                rows = conn.execute(
                    """
                    SELECT s.session_id, s.user_id, s.title, s.created_at, s.updated_at,
                           COUNT(t.turn_id) AS turn_count
                    FROM sessions s
                    LEFT JOIN session_turns t ON s.session_id = t.session_id
                    WHERE s.user_id = ?
                    GROUP BY s.session_id
                    ORDER BY s.updated_at DESC
                    """,
                    (user_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT s.session_id, s.user_id, s.title, s.created_at, s.updated_at,
                           COUNT(t.turn_id) AS turn_count
                    FROM sessions s
                    LEFT JOIN session_turns t ON s.session_id = t.session_id
                    GROUP BY s.session_id
                    ORDER BY s.updated_at DESC
                    """
                ).fetchall()
        return [dict(r) for r in rows]

    # ---- Tier 2: Long-Term Episodic & Profile Memory ----

    def upsert_memory(
        self,
        user_id: str,
        memory_key: str,
        memory_type: str,
        content: str,
        importance: float = 0.80,
        confidence: float = 0.95,
        ttl_days: int | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        if memory_type not in self.VALID_TYPES:
            raise ValueError(f"Unsupported memory_type: {memory_type}")
        current_dt = now or utc_now()
        ts = iso_utc(current_dt)
        expires_at = (
            iso_utc(current_dt + timedelta(days=ttl_days)) if ttl_days is not None else None
        )
        new_id = f"mem_{uuid.uuid4().hex[:8]}"

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM memories WHERE user_id = ? AND memory_key = ? AND status = 'active'",
                (user_id, memory_key),
            ).fetchone()

            action = "CREATED"
            superseded_id = None
            if existing is not None:
                if existing["content"].strip() == content.strip():
                    conn.execute(
                        "UPDATE memories SET updated_at = ?, confidence = MAX(confidence, ?) "
                        "WHERE memory_id = ?",
                        (ts, float(confidence), existing["memory_id"]),
                    )
                    return {
                        "memory_id": existing["memory_id"],
                        "action": "UNCHANGED",
                        "superseded_id": None,
                    }
                superseded_id = existing["memory_id"]
                action = "SUPERSEDED"
                conn.execute(
                    "UPDATE memories SET status = 'superseded', updated_at = ? WHERE memory_id = ?",
                    (ts, superseded_id),
                )
                conn.execute(
                    "INSERT INTO memory_audit(memory_id, user_id, memory_key, action, old_content, new_content, created_at) "
                    "VALUES (?, ?, ?, 'SUPERSEDED', ?, ?, ?)",
                    (superseded_id, user_id, memory_key, existing["content"], content, ts),
                )

            conn.execute(
                """
                INSERT INTO memories(
                    memory_id, user_id, memory_key, memory_type, content,
                    importance, confidence, access_count, ttl_days, status,
                    created_at, updated_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 'active', ?, ?, ?)
                """,
                (
                    new_id,
                    user_id,
                    memory_key,
                    memory_type,
                    content,
                    round(float(importance), 3),
                    round(float(confidence), 3),
                    ttl_days,
                    ts,
                    ts,
                    expires_at,
                ),
            )
            conn.execute(
                "INSERT INTO memory_audit(memory_id, user_id, memory_key, action, old_content, new_content, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    new_id,
                    user_id,
                    memory_key,
                    action,
                    existing["content"] if existing else None,
                    content,
                    ts,
                ),
            )

        return {"memory_id": new_id, "action": action, "superseded_id": superseded_id}

    def forget_memory(
        self, memory_id: str, reason: str = "user_requested", now: datetime | None = None
    ) -> bool:
        ts = iso_utc(now or utc_now())
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM memories WHERE memory_id = ? AND status = 'active'",
                (memory_id,),
            ).fetchone()
            if row is None:
                return False
            conn.execute(
                "UPDATE memories SET status = 'forgotten', updated_at = ? WHERE memory_id = ?",
                (ts, memory_id),
            )
            conn.execute(
                "INSERT INTO memory_audit(memory_id, user_id, memory_key, action, old_content, new_content, created_at) "
                "VALUES (?, ?, ?, 'FORGOTTEN', ?, ?, ?)",
                (memory_id, row["user_id"], row["memory_key"], row["content"], reason, ts),
            )
        return True

    def purge_expired(self, now: datetime | None = None) -> int:
        ts = iso_utc(now or utc_now())
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT memory_id, user_id, memory_key, content FROM memories "
                "WHERE status = 'active' AND expires_at IS NOT NULL AND expires_at <= ?",
                (ts,),
            ).fetchall()
            for r in rows:
                conn.execute(
                    "UPDATE memories SET status = 'expired', updated_at = ? WHERE memory_id = ?",
                    (ts, r["memory_id"]),
                )
                conn.execute(
                    "INSERT INTO memory_audit(memory_id, user_id, memory_key, action, old_content, new_content, created_at) "
                    "VALUES (?, ?, ?, 'EXPIRED', ?, 'ttl_elapsed', ?)",
                    (r["memory_id"], r["user_id"], r["memory_key"], r["content"], ts),
                )
        return len(rows)

    def get_active_memories(
        self, user_id: str, now: datetime | None = None
    ) -> list[MemoryRecord]:
        self.purge_expired(now=now)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM memories WHERE user_id = ? AND status = 'active' "
                "ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        return [MemoryRecord(**dict(r)) for r in rows]

    def record_access(self, memory_ids: list[str]) -> None:
        if not memory_ids:
            return
        with self._connect() as conn:
            for mid in memory_ids:
                conn.execute(
                    "UPDATE memories SET access_count = access_count + 1 WHERE memory_id = ?",
                    (mid,),
                )

    def get_audit_log(self, user_id: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if user_id:
                rows = conn.execute(
                    "SELECT * FROM memory_audit WHERE user_id = ? ORDER BY audit_id DESC LIMIT ?",
                    (user_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM memory_audit ORDER BY audit_id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    def get_stats(self, user_id: str | None = None) -> dict[str, Any]:
        with self._connect() as conn:
            where = "WHERE user_id = ?" if user_id else ""
            params = (user_id,) if user_id else ()
            sessions = conn.execute(f"SELECT COUNT(*) FROM sessions {where}", params).fetchone()[0]
            turns = conn.execute(f"SELECT COUNT(*) FROM session_turns {where}", params).fetchone()[0]
            by_status = dict(
                conn.execute(
                    f"SELECT status, COUNT(*) FROM memories {where} GROUP BY status", params
                ).fetchall()
            )
            active_where = "WHERE user_id = ? AND status = 'active'" if user_id else "WHERE status = 'active'"
            by_type = dict(
                conn.execute(
                    f"SELECT memory_type, COUNT(*) FROM memories {active_where} GROUP BY memory_type",
                    params,
                ).fetchall()
            )
            audit_count = conn.execute(
                f"SELECT COUNT(*) FROM memory_audit {where}", params
            ).fetchone()[0]
        return {
            "sessions": int(sessions),
            "turns": int(turns),
            "active_memories": int(by_status.get("active", 0)),
            "superseded_memories": int(by_status.get("superseded", 0)),
            "forgotten_memories": int(by_status.get("forgotten", 0)),
            "expired_memories": int(by_status.get("expired", 0)),
            "by_type": {k: int(v) for k, v in by_type.items()},
            "audit_events": int(audit_count),
        }
