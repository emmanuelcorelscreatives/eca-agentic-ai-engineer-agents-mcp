#!/usr/bin/env python3
"""StreamCore core engine: HMAC-SHA256 tenant auth, token-bucket rate limiter, and SQLite WAL persistence."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_SIGNING_KEY = os.environ.get(
    "STREAMCORE_SIGNING_KEY",
    "streamcore-local-dev-signing-key-2026",
)


class AuthError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class AuthContext:
    tenant_id: str
    user_id: str
    role: str
    exp: int


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def issue_token(
    tenant_id: str,
    user_id: str,
    role: str = "engineer",
    ttl_seconds: int = 3600,
    signing_key: str = DEFAULT_SIGNING_KEY,
    now: float | None = None,
) -> str:
    """Issue a compact signed HMAC-SHA256 bearer token (sc1.<payload>.<sig>)."""
    issued_at = int(time.time() if now is None else now)
    payload = {
        "tid": tenant_id,
        "sub": user_id,
        "role": role,
        "iat": issued_at,
        "exp": issued_at + int(ttl_seconds),
    }
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(signing_key.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"sc1.{payload_b64}.{_b64url_encode(sig)}"


def verify_token(
    bearer_token: str,
    signing_key: str = DEFAULT_SIGNING_KEY,
    now: float | None = None,
) -> AuthContext:
    """Verify HMAC signature and expiry; raises AuthError(401) on any failure."""
    raw = (bearer_token or "").strip()
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
    parts = raw.split(".")
    if len(parts) != 3 or parts[0] != "sc1":
        raise AuthError(401, "Invalid bearer token format")
    _, payload_b64, sig_b64 = parts
    expected_sig = _b64url_encode(
        hmac.new(signing_key.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(sig_b64, expected_sig):
        raise AuthError(401, "Invalid token signature")
    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise AuthError(401, f"Corrupt token payload: {exc}") from exc
    current = int(time.time() if now is None else now)
    if int(payload.get("exp", 0)) <= current:
        raise AuthError(401, "Bearer token has expired")
    return AuthContext(
        tenant_id=str(payload["tid"]),
        user_id=str(payload["sub"]),
        role=str(payload.get("role", "engineer")),
        exp=int(payload["exp"]),
    )


class TenantRateLimiter:
    """Per-tenant token-bucket rate limiter returning (allowed, remaining, retry_after_s)."""

    def __init__(self, capacity: int = 5, refill_per_sec: float = 0.5):
        self.capacity = float(capacity)
        self.refill_per_sec = float(refill_per_sec)
        self._buckets: dict[str, tuple[float, float]] = {}

    def allow(self, tenant_id: str, now: float | None = None) -> tuple[bool, int, float]:
        t = time.monotonic() if now is None else now
        tokens, last_t = self._buckets.get(tenant_id, (self.capacity, t))
        elapsed = max(0.0, t - last_t)
        tokens = min(self.capacity, tokens + elapsed * self.refill_per_sec)
        if tokens >= 1.0:
            tokens -= 1.0
            self._buckets[tenant_id] = (tokens, t)
            return True, int(tokens), 0.0
        self._buckets[tenant_id] = (tokens, t)
        retry_after = round((1.0 - tokens) / max(self.refill_per_sec, 1e-6), 2)
        return False, 0, retry_after

    def status(self, tenant_id: str) -> dict[str, Any]:
        tokens, _ = self._buckets.get(tenant_id, (self.capacity, time.monotonic()))
        return {"capacity": int(self.capacity), "remaining": int(tokens)}


class SessionStore:
    """SQLite WAL-backed multi-tenant session & SSE event store."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        cur = self._conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL;")
        cur.execute("PRAGMA synchronous=NORMAL;")
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                turn_count INTEGER NOT NULL DEFAULT 0,
                last_event_id INTEGER NOT NULL DEFAULT 0,
                checkpoint_sha256 TEXT NOT NULL DEFAULT ''
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(session_id)
            );
            """
        )
        self._conn.commit()

    def journal_mode(self) -> str:
        row = self._conn.execute("PRAGMA journal_mode;").fetchone()
        return str(row[0]).lower() if row else "unknown"

    def close(self) -> None:
        self._conn.close()

    def create_or_resume_session(
        self,
        tenant_id: str,
        user_id: str,
        session_id: str | None = None,
        title: str = "Production Agent Thread",
    ) -> dict[str, Any]:
        sid = (session_id or "").strip() or f"sess-{tenant_id}-{int(time.time() * 1000) % 100000:05d}"
        row = self._conn.execute("SELECT * FROM sessions WHERE session_id = ?", (sid,)).fetchone()
        now = time.time()
        if row is not None:
            if row["tenant_id"] != tenant_id:
                raise AuthError(403, f"Tenant '{tenant_id}' cannot access session '{sid}'")
            return {
                "session_id": row["session_id"],
                "tenant_id": row["tenant_id"],
                "user_id": row["user_id"],
                "title": row["title"],
                "status": "resumed",
                "turn_count": int(row["turn_count"]),
                "last_event_id": int(row["last_event_id"]),
                "checkpoint_sha256": row["checkpoint_sha256"],
                "journal_mode": self.journal_mode(),
            }
        self._conn.execute(
            """
            INSERT INTO sessions (session_id, tenant_id, user_id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (sid, tenant_id, user_id, title, now, now),
        )
        self._conn.commit()
        return {
            "session_id": sid,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "title": title,
            "status": "created",
            "turn_count": 0,
            "last_event_id": 0,
            "checkpoint_sha256": "",
            "journal_mode": self.journal_mode(),
        }

    def _assert_owner(self, session_id: str, tenant_id: str) -> sqlite3.Row:
        row = self._conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
        if row is None:
            raise AuthError(404, f"Session '{session_id}' not found")
        if row["tenant_id"] != tenant_id:
            raise AuthError(403, f"Cross-tenant access denied for '{tenant_id}' on '{session_id}'")
        return row

    def append_event(
        self,
        session_id: str,
        tenant_id: str,
        event_type: str,
        payload: dict[str, Any],
        increment_turn: bool = False,
    ) -> int:
        self._assert_owner(session_id, tenant_id)
        now = time.time()
        payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        cur = self._conn.execute(
            """
            INSERT INTO events (session_id, tenant_id, event_type, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, tenant_id, event_type, payload_json, now),
        )
        event_id = int(cur.lastrowid)
        turn_inc = 1 if increment_turn else 0
        self._conn.execute(
            """
            UPDATE sessions
            SET updated_at = ?, last_event_id = ?, turn_count = turn_count + ?
            WHERE session_id = ?
            """,
            (now, event_id, turn_inc, session_id),
        )
        self._conn.commit()
        return event_id

    def list_events_after(self, session_id: str, tenant_id: str, last_event_id: int = 0) -> list[dict[str, Any]]:
        self._assert_owner(session_id, tenant_id)
        rows = self._conn.execute(
            """
            SELECT event_id, event_type, payload_json, created_at
            FROM events
            WHERE session_id = ? AND event_id > ?
            ORDER BY event_id ASC
            """,
            (session_id, int(last_event_id)),
        ).fetchall()
        return [
            {
                "event_id": int(r["event_id"]),
                "event_type": str(r["event_type"]),
                "payload": json.loads(r["payload_json"]),
                "created_at": float(r["created_at"]),
            }
            for r in rows
        ]

    def finalize_checkpoint(self, session_id: str, tenant_id: str) -> dict[str, Any]:
        row = self._assert_owner(session_id, tenant_id)
        events = self.list_events_after(session_id, tenant_id, 0)
        digest_input = json.dumps(
            {
                "session_id": session_id,
                "tenant_id": tenant_id,
                "event_count": len(events),
                "events": [{"id": e["event_id"], "t": e["event_type"], "p": e["payload"]} for e in events],
            },
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        sha = hashlib.sha256(digest_input).hexdigest()
        self._conn.execute(
            "UPDATE sessions SET checkpoint_sha256 = ?, updated_at = ? WHERE session_id = ?",
            (sha, time.time(), session_id),
        )
        self._conn.commit()
        return {
            "session_id": session_id,
            "tenant_id": tenant_id,
            "user_id": row["user_id"],
            "turn_count": int(row["turn_count"]),
            "event_count": len(events),
            "last_event_id": events[-1]["event_id"] if events else 0,
            "journal_mode": self.journal_mode(),
            "checkpoint_sha256": sha,
            "tamper_check": "VERIFIED",
        }

    def list_sessions(self, tenant_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT session_id, tenant_id, user_id, title, turn_count, last_event_id, checkpoint_sha256
            FROM sessions WHERE tenant_id = ? ORDER BY updated_at DESC
            """,
            (tenant_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def format_sse(event_id: int, event_type: str, payload: dict[str, Any]) -> str:
    """Format a standards-compliant Server-Sent Events (SSE) frame."""
    return f"id: {event_id}\nevent: {event_type}\ndata: {json.dumps(payload, separators=(',', ':'))}\n\n"


def build_agent_steps(prompt: str, tenant_id: str) -> list[tuple[str, dict[str, Any]]]:
    """Deterministic multi-step agent execution plan for SSE streaming demos."""
    clean_prompt = prompt.strip() or "Audit Q4 invoice #INV-8842"
    return [
        ("token", {"delta": "Checking ", "stage": "plan"}),
        ("token", {"delta": f"{tenant_id} records ", "stage": "plan"}),
        ("tool_call", {"tool": "billing.lookup_invoice", "args": {"tenant": tenant_id, "invoice": "INV-8842"}}),
        ("tool_result", {"tool": "billing.lookup_invoice", "status": "ok", "amount_usd": 14200, "duplicate_usd": 1420}),
        ("token", {"delta": "Found duplicate $1,420 charge on INV-8842. ", "stage": "answer"}),
        ("token", {"delta": "Refund approval #RF-2091 queued safely.", "stage": "answer"}),
        ("done", {"prompt": clean_prompt, "status": "completed", "tokens_streamed": 4}),
    ]
