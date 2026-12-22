"""Durable SQLite WAL job queue with idempotency keys, backoff retries, and DLQ."""

from __future__ import annotations
import json, sqlite3, time
from pathlib import Path
from typing import Any


class JobStore:
    def __init__(self, db_path: str | Path = "event_agent.db") -> None:
        self.db_path = Path(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    source TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'queued',
                    attempts INTEGER NOT NULL DEFAULT 0,
                    max_attempts INTEGER NOT NULL DEFAULT 3,
                    next_run_at REAL NOT NULL,
                    last_error TEXT DEFAULT '',
                    result_json TEXT DEFAULT '',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS worker_heartbeats (
                    worker_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    processed_count INTEGER NOT NULL DEFAULT 0,
                    last_seen_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cron_schedules (
                    name TEXT PRIMARY KEY,
                    cron_expr TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    last_run_at REAL DEFAULT 0,
                    run_count INTEGER NOT NULL DEFAULT 0
                );
                """
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO cron_schedules (name, cron_expr, event_type, enabled)
                VALUES
                  ('daily_health_digest', '*/15 * * * *', 'cron.daily_health_digest', 1),
                  ('stale_ticket_sweep', '0 * * * *', 'cron.stale_ticket_sweep', 1)
                """
            )

    def enqueue_job(
        self,
        *,
        idempotency_key: str,
        source: str,
        event_type: str,
        payload: dict[str, Any],
        max_attempts: int = 3,
    ) -> tuple[int, bool]:
        now = time.time()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM jobs WHERE idempotency_key = ?", (idempotency_key,)
            ).fetchone()
            if existing:
                return int(existing["id"]), False
            cur = conn.execute(
                """
                INSERT INTO jobs (
                    idempotency_key, source, event_type, payload_json,
                    status, attempts, max_attempts, next_run_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'queued', 0, ?, ?, ?, ?)
                """,
                (idempotency_key, source, event_type, json.dumps(payload), max_attempts, now, now, now),
            )
            return int(cur.lastrowid), True

    def claim_next_job(self) -> dict[str, Any] | None:
        now = time.time()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                """
                SELECT * FROM jobs
                WHERE status IN ('queued', 'retrying') AND next_run_at <= ?
                ORDER BY next_run_at ASC, id ASC
                LIMIT 1
                """,
                (now,),
            ).fetchone()
            if not row:
                conn.rollback()
                return None
            conn.execute(
                "UPDATE jobs SET status = 'running', attempts = attempts + 1, updated_at = ? WHERE id = ?",
                (now, row["id"]),
            )
            updated = conn.execute("SELECT * FROM jobs WHERE id = ?", (row["id"],)).fetchone()
            conn.commit()
            return dict(updated)

    def mark_completed(self, job_id: int, result: dict[str, Any]) -> None:
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                "UPDATE jobs SET status = 'completed', result_json = ?, last_error = '', updated_at = ? WHERE id = ?",
                (json.dumps(result), now, job_id),
            )

    def mark_failed_or_retry(self, job_id: int, error: str, base_backoff_s: float = 0.6) -> str:
        now = time.time()
        with self._connect() as conn:
            row = conn.execute("SELECT attempts, max_attempts FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                return "missing"
            if row["attempts"] >= row["max_attempts"]:
                conn.execute(
                    "UPDATE jobs SET status = 'dead_letter', last_error = ?, updated_at = ? WHERE id = ?",
                    (error, now, job_id),
                )
                return "dead_letter"
            delay = round(base_backoff_s * (2 ** (row["attempts"] - 1)), 2)
            conn.execute(
                "UPDATE jobs SET status = 'retrying', last_error = ?, next_run_at = ?, updated_at = ? WHERE id = ?",
                (f"{error} (retry in {delay}s)", now + delay, now, job_id),
            )
            return "retrying"

    def replay_dead_letter(self, job_id: int, patched_payload: dict[str, Any] | None = None) -> bool:
        now = time.time()
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM jobs WHERE id = ? AND status = 'dead_letter'", (job_id,)).fetchone()
            if not row:
                return False
            payload = patched_payload if patched_payload is not None else json.loads(row["payload_json"])
            payload.pop("simulate_failure", None)
            conn.execute(
                """
                UPDATE jobs
                SET status = 'queued', attempts = 0, payload_json = ?,
                    last_error = '', next_run_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (json.dumps(payload), now, now, job_id),
            )
            return True

    def record_heartbeat(self, worker_id: str, status: str, processed_count: int) -> None:
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO worker_heartbeats (worker_id, status, processed_count, last_seen_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(worker_id) DO UPDATE SET
                  status = excluded.status,
                  processed_count = excluded.processed_count,
                  last_seen_at = excluded.last_seen_at
                """,
                (worker_id, status, processed_count, now),
            )

    def mark_cron_fired(self, name: str) -> None:
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                "UPDATE cron_schedules SET last_run_at = ?, run_count = run_count + 1 WHERE name = ?",
                (now, name),
            )

    def get_job(self, job_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return dict(row) if row else None

    def get_snapshot(self) -> dict[str, Any]:
        with self._connect() as conn:
            jobs = [dict(r) for r in conn.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 25").fetchall()]
            workers = [dict(r) for r in conn.execute("SELECT * FROM worker_heartbeats ORDER BY worker_id").fetchall()]
            crons = [dict(r) for r in conn.execute("SELECT * FROM cron_schedules ORDER BY name").fetchall()]
        counts = {"total": len(jobs), "queued": 0, "running": 0, "retrying": 0, "completed": 0, "dead_letter": 0}
        for j in jobs:
            st = j["status"]
            if st in counts:
                counts[st] += 1
        return {"counts": counts, "jobs": jobs, "workers": workers, "crons": crons}
