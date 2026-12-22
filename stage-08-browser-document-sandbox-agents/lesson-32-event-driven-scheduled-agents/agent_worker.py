"""Long-running background agent worker + idempotent Cron trigger scheduler."""

from __future__ import annotations
import asyncio, datetime, json
from typing import Any
from job_store import JobStore


class EventAgentExecutor:
    """Deterministic production-style triage & automation agent for event jobs."""

    def execute(self, job: dict[str, Any]) -> dict[str, Any]:
        event_type = job["event_type"]
        payload = json.loads(job["payload_json"])

        if payload.get("simulate_failure"):
            raise RuntimeError("Upstream billing API 503 timeout on invoice sync")

        if event_type == "github.issue_opened":
            title = payload.get("title", "Untitled issue")
            repo = payload.get("repo", "eca/agent-platform")
            severity = "P1-HIGH" if any(k in title.lower() for k in ("crash", "timeout", "500", "auth")) else "P2-NORMAL"
            return {
                "agent": "github_triage_agent",
                "severity": severity,
                "repo": repo,
                "recommended_owner": "sre-oncall" if severity == "P1-HIGH" else "backend-triage",
                "summary": f"Triaged '{title}' as {severity}; drafted reproduction checklist.",
            }

        if event_type == "stripe.payment_failed":
            customer = payload.get("customer", "cust_unknown")
            amount = payload.get("amount_usd", 0)
            reason = payload.get("decline_code", "insufficient_funds")
            return {
                "agent": "revenue_recovery_agent",
                "customer": customer,
                "amount_usd": amount,
                "action": "send_smart_retry_link",
                "summary": f"Prepared dunning recovery for {customer} ($ {amount}, code={reason}).",
            }

        if event_type == "cron.daily_health_digest":
            return {
                "agent": "ops_digest_agent",
                "schedule": payload.get("schedule", "daily_health_digest"),
                "window": payload.get("bucket", "manual"),
                "summary": "Aggregated queue latency, worker heartbeats, and DLQ counts into ops digest.",
            }

        if event_type == "cron.stale_ticket_sweep":
            return {
                "agent": "sla_watchdog_agent",
                "schedule": payload.get("schedule", "stale_ticket_sweep"),
                "summary": "Scanned open tickets older than 24h and escalated 2 SLA warnings.",
            }

        return {
            "agent": "generic_event_agent",
            "event_type": event_type,
            "summary": f"Processed event {event_type} cleanly.",
        }


class BackgroundWorker:
    def __init__(
        self,
        store: JobStore,
        worker_id: str = "worker-alpha-1",
        poll_interval_s: float = 0.25,
        base_backoff_s: float = 0.6,
    ) -> None:
        self.store = store
        self.worker_id = worker_id
        self.poll_interval_s = poll_interval_s
        self.base_backoff_s = base_backoff_s
        self.executor = EventAgentExecutor()
        self.processed_count = 0
        self._stop = asyncio.Event()

    def process_one(self) -> dict[str, Any] | None:
        job = self.store.claim_next_job()
        if not job:
            self.store.record_heartbeat(self.worker_id, "idle", self.processed_count)
            return None
        self.store.record_heartbeat(self.worker_id, f"running:#{job['id']}", self.processed_count)
        try:
            result = self.executor.execute(job)
            self.store.mark_completed(job["id"], result)
            self.processed_count += 1
            self.store.record_heartbeat(self.worker_id, "idle", self.processed_count)
            return {"job_id": job["id"], "status": "completed", "result": result}
        except Exception as exc:
            next_state = self.store.mark_failed_or_retry(
                job["id"], str(exc), base_backoff_s=self.base_backoff_s
            )
            self.store.record_heartbeat(self.worker_id, "idle", self.processed_count)
            return {"job_id": job["id"], "status": next_state, "error": str(exc)}

    async def run_forever(self) -> None:
        self.store.record_heartbeat(self.worker_id, "idle", self.processed_count)
        while not self._stop.is_set():
            self.process_one()
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.poll_interval_s)
            except asyncio.TimeoutError:
                pass

    def stop(self) -> None:
        self._stop.set()


class CronScheduler:
    """Enqueues scheduled agent runs with time-bucketed idempotency keys."""

    def __init__(self, store: JobStore, tick_seconds: float = 30.0) -> None:
        self.store = store
        self.tick_seconds = tick_seconds
        self._stop = asyncio.Event()

    def trigger_schedule(self, name: str, bucket: str | None = None) -> tuple[int, bool]:
        snap = self.store.get_snapshot()
        sched = next((c for c in snap["crons"] if c["name"] == name), None)
        if not sched:
            raise KeyError(f"Unknown cron schedule: {name}")
        ts_bucket = bucket or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        idem_key = f"cron:{name}:{ts_bucket}"
        job_id, created = self.store.enqueue_job(
            idempotency_key=idem_key,
            source="cron",
            event_type=sched["event_type"],
            payload={"schedule": name, "cron_expr": sched["cron_expr"], "bucket": ts_bucket},
        )
        if created:
            self.store.mark_cron_fired(name)
        return job_id, created

    async def run_forever(self) -> None:
        while not self._stop.is_set():
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.tick_seconds)
            except asyncio.TimeoutError:
                minute_bucket = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M")
                self.trigger_schedule("daily_health_digest", bucket=minute_bucket)

    def stop(self) -> None:
        self._stop.set()
