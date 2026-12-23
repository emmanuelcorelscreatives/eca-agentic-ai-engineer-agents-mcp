#!/usr/bin/env python3
"""End-to-end StreamCore CLI pipeline demo for Lesson 57."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from streamcore_store import (
    AuthError,
    SessionStore,
    TenantRateLimiter,
    build_agent_steps,
    format_sse,
    issue_token,
    verify_token,
)


def main() -> None:
    db_file = Path(tempfile.gettempdir()) / "streamcore_cli_demo.db"
    if db_file.exists():
        db_file.unlink()

    store = SessionStore(db_file)
    limiter = TenantRateLimiter(capacity=3, refill_per_sec=0.5)

    print("=== 1. Issue Signed HMAC-SHA256 Tenant Tokens ===")
    acme_tok = issue_token("acme-corp", "ada-billing", role="lead-engineer")
    globex_tok = issue_token("globex-inc", "mallory-ops", role="analyst")
    print(f"  acme-corp  token: {acme_tok[:48]}...")
    print(f"  globex-inc token: {globex_tok[:48]}...")

    print("=== 2. Create SQLite WAL Session (acme-corp) ===")
    ctx_acme = verify_token(acme_tok)
    sess = store.create_or_resume_session(ctx_acme.tenant_id, ctx_acme.user_id, "sess-acme-01", "Q4 Invoice Audit")
    print(f"  session_id={sess['session_id']} tenant={sess['tenant_id']} status={sess['status']} journal_mode={sess['journal_mode']}")

    print("=== 3. Stream Async SSE Agent Turn (X-Accel-Buffering: no) ===")
    allowed, rem, _ = limiter.allow(ctx_acme.tenant_id)
    assert allowed
    for idx, (ev_type, payload) in enumerate(build_agent_steps("Audit INV-8842 and queue refund", ctx_acme.tenant_id)):
        eid = store.append_event("sess-acme-01", ctx_acme.tenant_id, ev_type, payload, increment_turn=(idx == 0))
        print(f"  id: {eid} | event: {ev_type:<11} | data: {json.dumps(payload, separators=(',', ':'))}")
    receipt_before = store.finalize_checkpoint("sess-acme-01", ctx_acme.tenant_id)
    print(f"  -> Rate-limit remaining: {rem}/3 | Checkpoint SHA-256: {receipt_before['checkpoint_sha256'][:24]}...")

    print("=== 4. Last-Event-ID Reconnect Replay (after id=4) ===")
    missed = store.list_events_after("sess-acme-01", ctx_acme.tenant_id, last_event_id=4)
    print(f"  Replayed {len(missed)} missed SSE events: {[m['event_id'] for m in missed]}")

    print("=== 5. Simulate Full Backend Restart (Close & Reopen SQLite WAL) ===")
    store.close()
    reopened = SessionStore(db_file)
    receipt_after = reopened.finalize_checkpoint("sess-acme-01", ctx_acme.tenant_id)
    match = receipt_before["checkpoint_sha256"] == receipt_after["checkpoint_sha256"]
    print(f"  Journal mode: {receipt_after['journal_mode'].upper()} | Events recovered: {receipt_after['event_count']} | SHA-256 match: {match}")

    print("=== 6. Cross-Tenant Hijack Attempt (globex-inc -> sess-acme-01) ===")
    ctx_globex = verify_token(globex_tok)
    try:
        reopened.list_events_after("sess-acme-01", ctx_globex.tenant_id, 0)
    except AuthError as err:
        print(f"  HTTP {err.status_code} BLOCKED: {err.detail}")

    print("=== 7. Per-Tenant Token-Bucket Rate Limit Burst ===")
    for attempt in range(2, 5):
        ok, left, retry = limiter.allow(ctx_acme.tenant_id)
        status = "200 OK" if ok else f"429 TOO MANY REQUESTS (retry_after={retry}s)"
        print(f"  Request #{attempt}: {status} (remaining={left})")
    reopened.close()


if __name__ == "__main__":
    main()
