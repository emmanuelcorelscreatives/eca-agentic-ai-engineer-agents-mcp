"""Automated pytest suite for Lesson 32: Event-Driven & Scheduled Agents."""

from __future__ import annotations
import json
from fastapi.testclient import TestClient
from webhook_server import create_app, sign_payload


def make_client(tmp_path):
    app = create_app(db_path=tmp_path / "test_events.db", start_background=False)
    return TestClient(app), app


def test_valid_hmac_webhook_accepted(tmp_path):
    client, _ = make_client(tmp_path)
    body = json.dumps({"event_type": "github.issue_opened", "payload": {"title": "Auth crash"}}).encode()
    r = client.post(
        "/webhooks/events",
        content=body,
        headers={"X-Hub-Signature-256": sign_payload(body), "X-Idempotency-Key": "wh-1001"},
    )
    assert r.status_code == 202
    assert r.json()["status"] == "accepted"
    assert r.json()["job_id"] == 1


def test_forged_hmac_signature_rejected(tmp_path):
    client, _ = make_client(tmp_path)
    body = json.dumps({"event_type": "github.issue_opened", "payload": {"title": "Spoof"}}).encode()
    r = client.post(
        "/webhooks/events",
        content=body,
        headers={"X-Hub-Signature-256": "sha256=forged_invalid_sig", "X-Idempotency-Key": "wh-1002"},
    )
    assert r.status_code == 401
    assert "Invalid HMAC-SHA256" in r.json()["detail"]


def test_duplicate_idempotency_key_deduplicated(tmp_path):
    client, app = make_client(tmp_path)
    body = json.dumps({"event_type": "stripe.payment_failed", "payload": {"customer": "c1", "amount_usd": 99}}).encode()
    headers = {"X-Hub-Signature-256": sign_payload(body), "X-Idempotency-Key": "idem-dup-42"}
    r1 = client.post("/webhooks/events", content=body, headers=headers)
    r2 = client.post("/webhooks/events", content=body, headers=headers)
    assert r1.status_code == 202
    assert r2.status_code == 200
    assert r2.json()["status"] == "deduplicated"
    assert r2.json()["job_id"] == r1.json()["job_id"]
    assert app.state.store.get_snapshot()["counts"]["total"] == 1


def test_worker_executes_queued_job_to_completed(tmp_path):
    client, app = make_client(tmp_path)
    body = json.dumps({"event_type": "github.issue_opened", "payload": {"title": "Checkout 500 timeout"}}).encode()
    r = client.post("/webhooks/events", content=body, headers={"X-Hub-Signature-256": sign_payload(body), "X-Idempotency-Key": "wh-2001"})
    job_id = r.json()["job_id"]
    outcome = app.state.worker.process_one()
    assert outcome["status"] == "completed"
    assert outcome["result"]["severity"] == "P1-HIGH"
    assert app.state.store.get_job(job_id)["status"] == "completed"


def test_exponential_backoff_and_dead_letter_promotion(tmp_path):
    client, app = make_client(tmp_path)
    app.state.worker.base_backoff_s = 0.0
    body = json.dumps({"event_type": "billing.invoice_sync", "max_attempts": 3, "payload": {"simulate_failure": True}}).encode()
    r = client.post("/webhooks/events", content=body, headers={"X-Hub-Signature-256": sign_payload(body), "X-Idempotency-Key": "wh-fail-1"})
    job_id = r.json()["job_id"]
    assert app.state.worker.process_one()["status"] == "retrying"
    assert app.state.worker.process_one()["status"] == "retrying"
    assert app.state.worker.process_one()["status"] == "dead_letter"
    assert app.state.store.get_job(job_id)["status"] == "dead_letter"


def test_dead_letter_replay_recovers_job(tmp_path):
    client, app = make_client(tmp_path)
    app.state.worker.base_backoff_s = 0.0
    body = json.dumps({"event_type": "billing.invoice_sync", "max_attempts": 1, "payload": {"simulate_failure": True}}).encode()
    r = client.post("/webhooks/events", content=body, headers={"X-Hub-Signature-256": sign_payload(body), "X-Idempotency-Key": "wh-dlq-1"})
    job_id = r.json()["job_id"]
    assert app.state.worker.process_one()["status"] == "dead_letter"
    replay = client.post(f"/api/jobs/{job_id}/replay")
    assert replay.status_code == 200
    assert app.state.worker.process_one()["status"] == "completed"


def test_cron_scheduler_enqueues_idempotent_bucket(tmp_path):
    _, app = make_client(tmp_path)
    j1, c1 = app.state.scheduler.trigger_schedule("daily_health_digest", bucket="2026-12-22T15:00")
    j2, c2 = app.state.scheduler.trigger_schedule("daily_health_digest", bucket="2026-12-22T15:00")
    assert c1 is True
    assert c2 is False
    assert j1 == j2


def test_dashboard_api_returns_heartbeat_and_counts(tmp_path):
    client, app = make_client(tmp_path)
    app.state.worker.process_one()
    r = client.get("/api/dashboard")
    assert r.status_code == 200
    snap = r.json()
    assert len(snap["workers"]) == 1
    assert snap["workers"][0]["worker_id"] == "worker-alpha-1"
    assert len(snap["crons"]) == 2
