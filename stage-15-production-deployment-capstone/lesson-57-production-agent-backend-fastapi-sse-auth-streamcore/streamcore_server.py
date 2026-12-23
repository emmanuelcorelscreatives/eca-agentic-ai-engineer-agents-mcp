#!/usr/bin/env python3
"""StreamCore FastMCP Server — 4 production backend tools for Lesson 57."""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

from streamcore_store import (
    AuthError,
    SessionStore,
    TenantRateLimiter,
    build_agent_steps,
    format_sse,
    issue_token,
    verify_token,
)

DB_PATH = Path(os.environ.get("STREAMCORE_DB", "/tmp/streamcore_sessions.db"))
mcp = FastMCP("streamcore")
_store = SessionStore(DB_PATH)
_limiter = TenantRateLimiter(capacity=5, refill_per_sec=0.5)


def get_store() -> SessionStore:
    return _store


def get_limiter() -> TenantRateLimiter:
    return _limiter


@mcp.tool()
def issue_tenant_token(
    tenant_id: str,
    user_id: str,
    role: str = "engineer",
    ttl_seconds: int = 3600,
) -> dict[str, Any]:
    """Issue a signed HMAC-SHA256 bearer token scoped to a single tenant."""
    token = issue_token(tenant_id=tenant_id, user_id=user_id, role=role, ttl_seconds=ttl_seconds)
    ctx = verify_token(token)
    return {
        "tenant_id": ctx.tenant_id,
        "user_id": ctx.user_id,
        "role": ctx.role,
        "expires_at": ctx.exp,
        "bearer_token": token,
    }


@mcp.tool()
def create_or_resume_session(
    bearer_token: str,
    session_id: str = "",
    title: str = "Production Agent Thread",
) -> dict[str, Any]:
    """Authenticate tenant token and create or resume a SQLite WAL persisted session."""
    try:
        ctx = verify_token(bearer_token)
        return _store.create_or_resume_session(
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            session_id=session_id or None,
            title=title,
        )
    except AuthError as err:
        return {"error": err.detail, "http_status": err.status_code}


@mcp.tool()
def stream_agent_turn(
    bearer_token: str,
    session_id: str,
    prompt: str,
    last_event_id: int = 0,
) -> dict[str, Any]:
    """Run an authenticated, rate-limited async SSE agent turn with Last-Event-ID replay."""
    try:
        ctx = verify_token(bearer_token)
    except AuthError as err:
        return {"error": err.detail, "http_status": err.status_code}

    allowed, remaining, retry_after = _limiter.allow(ctx.tenant_id)
    if not allowed:
        return {
            "http_status": 429,
            "error": "Rate limit exceeded for tenant",
            "tenant_id": ctx.tenant_id,
            "retry_after_seconds": retry_after,
        }

    t0 = time.perf_counter()
    frames: list[str] = []
    replayed = 0
    try:
        if last_event_id > 0:
            missed = _store.list_events_after(session_id, ctx.tenant_id, last_event_id)
            for ev in missed:
                frames.append(format_sse(ev["event_id"], ev["event_type"], ev["payload"]))
            replayed = len(missed)

        steps = build_agent_steps(prompt, ctx.tenant_id)
        ttft_ms = 0.0
        for idx, (ev_type, payload) in enumerate(steps):
            ev_id = _store.append_event(
                session_id=session_id,
                tenant_id=ctx.tenant_id,
                event_type=ev_type,
                payload=payload,
                increment_turn=(idx == 0),
            )
            if idx == 0:
                ttft_ms = round((time.perf_counter() - t0) * 1000, 2)
            frames.append(format_sse(ev_id, ev_type, payload))

        receipt = _store.finalize_checkpoint(session_id, ctx.tenant_id)
        cp_id = _store.append_event(
            session_id=session_id,
            tenant_id=ctx.tenant_id,
            event_type="checkpoint",
            payload={"checkpoint_sha256": receipt["checkpoint_sha256"][:16], "events": receipt["event_count"]},
        )
        frames.append(format_sse(cp_id, "checkpoint", {"checkpoint_sha256": receipt["checkpoint_sha256"][:16]}))
        final_receipt = _store.finalize_checkpoint(session_id, ctx.tenant_id)
    except AuthError as err:
        return {"error": err.detail, "http_status": err.status_code}

    return {
        "http_status": 200,
        "headers": {"Content-Type": "text/event-stream", "Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        "session_id": session_id,
        "tenant_id": ctx.tenant_id,
        "ttft_ms": ttft_ms,
        "rate_limit_remaining": remaining,
        "replayed_events": replayed,
        "events_emitted": len(frames),
        "checkpoint_sha256": final_receipt["checkpoint_sha256"],
        "sse_frames": frames,
    }


@mcp.tool()
def audit_session_checkpoint(bearer_token: str, session_id: str) -> dict[str, Any]:
    """Re-open SQLite fresh to prove restart survival and verify tamper-evident SHA-256 receipt."""
    try:
        ctx = verify_token(bearer_token)
        fresh = SessionStore(_store.db_path)
        try:
            receipt = fresh.finalize_checkpoint(session_id, ctx.tenant_id)
            receipt["reopened_from_disk"] = True
            return receipt
        finally:
            fresh.close()
    except AuthError as err:
        return {"error": err.detail, "http_status": err.status_code}


if __name__ == "__main__":
    mcp.run()
