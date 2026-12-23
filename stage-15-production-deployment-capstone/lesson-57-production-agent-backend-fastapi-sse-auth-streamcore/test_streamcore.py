#!/usr/bin/env python3
"""Pytest suite for Lesson 57 (StreamCore — FastAPI, Async SSE, HMAC Auth & SQLite WAL)."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import streamcore_server as srv
import streamcore_workbench as wb
from streamcore_store import (
    AuthError,
    SessionStore,
    TenantRateLimiter,
    format_sse,
    issue_token,
    verify_token,
)


def test_01_hmac_token_issue_and_verify():
    tok = issue_token("acme-corp", "ada", role="admin", ttl_seconds=600)
    ctx = verify_token(tok)
    assert ctx.tenant_id == "acme-corp"
    assert ctx.user_id == "ada"
    assert ctx.role == "admin"


def test_02_tampered_and_expired_tokens_rejected_401():
    tok = issue_token("acme-corp", "ada", ttl_seconds=600)
    tampered = tok[:-4] + "AAAA"
    with pytest.raises(AuthError) as exc1:
        verify_token(tampered)
    assert exc1.value.status_code == 401

    expired = issue_token("acme-corp", "ada", ttl_seconds=-10)
    with pytest.raises(AuthError) as exc2:
        verify_token(expired)
    assert exc2.value.status_code == 401


def test_03_sqlite_wal_mode_and_session_create(tmp_path: Path):
    st = SessionStore(tmp_path / "sessions.db")
    try:
        assert st.journal_mode() == "wal"
        s = st.create_or_resume_session("acme-corp", "ada", "sess-1", "Test Thread")
        assert s["status"] == "created"
        s2 = st.create_or_resume_session("acme-corp", "ada", "sess-1")
        assert s2["status"] == "resumed"
    finally:
        st.close()


def test_04_cross_tenant_session_hijack_blocked_403(tmp_path: Path):
    st = SessionStore(tmp_path / "iso.db")
    try:
        st.create_or_resume_session("acme-corp", "ada", "sess-secret")
        with pytest.raises(AuthError) as exc:
            st.create_or_resume_session("globex-inc", "mallory", "sess-secret")
        assert exc.value.status_code == 403
        with pytest.raises(AuthError) as exc2:
            st.list_events_after("sess-secret", "globex-inc", 0)
        assert exc2.value.status_code == 403
    finally:
        st.close()


def test_05_sse_frame_format_compliance():
    frame = format_sse(7, "tool_call", {"tool": "billing.lookup_invoice"})
    assert frame.startswith("id: 7\nevent: tool_call\ndata: ")
    assert frame.endswith("\n\n")


def test_06_last_event_id_reconnect_replay(tmp_path: Path):
    st = SessionStore(tmp_path / "replay.db")
    try:
        st.create_or_resume_session("acme-corp", "ada", "sess-r")
        ids = [st.append_event("sess-r", "acme-corp", "token", {"i": i}) for i in range(5)]
        replayed = st.list_events_after("sess-r", "acme-corp", last_event_id=ids[2])
        assert [e["event_id"] for e in replayed] == ids[3:]
    finally:
        st.close()


def test_07_restart_survival_and_sha256_checkpoint(tmp_path: Path):
    db = tmp_path / "restart.db"
    st1 = SessionStore(db)
    st1.create_or_resume_session("acme-corp", "ada", "sess-persist")
    st1.append_event("sess-persist", "acme-corp", "token", {"delta": "Hello"}, increment_turn=True)
    st1.append_event("sess-persist", "acme-corp", "done", {"status": "ok"})
    cp1 = st1.finalize_checkpoint("sess-persist", "acme-corp")
    st1.close()

    st2 = SessionStore(db)
    try:
        cp2 = st2.finalize_checkpoint("sess-persist", "acme-corp")
        assert cp2["checkpoint_sha256"] == cp1["checkpoint_sha256"]
        assert cp2["event_count"] == 2
        assert cp2["turn_count"] == 1
    finally:
        st2.close()


def test_08_per_tenant_token_bucket_rate_limiter():
    rl = TenantRateLimiter(capacity=2, refill_per_sec=1.0)
    t0 = 1000.0
    assert rl.allow("acme-corp", now=t0)[0] is True
    assert rl.allow("acme-corp", now=t0)[0] is True
    ok, rem, retry = rl.allow("acme-corp", now=t0)
    assert ok is False and rem == 0 and retry == 1.0
    assert rl.allow("globex-inc", now=t0)[0] is True
    assert rl.allow("acme-corp", now=t0 + 1.1)[0] is True


def test_09_mcp_issue_and_session_tools(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(srv, "_store", SessionStore(tmp_path / "mcp1.db"))
    tok_res = srv.issue_tenant_token("acme-corp", "ada")
    sess = srv.create_or_resume_session(tok_res["bearer_token"], "sess-mcp-1", "MCP Thread")
    assert sess["status"] == "created"
    assert sess["journal_mode"] == "wal"


def test_10_mcp_stream_agent_turn_headers_and_events(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(srv, "_store", SessionStore(tmp_path / "mcp2.db"))
    monkeypatch.setattr(srv, "_limiter", TenantRateLimiter(capacity=5, refill_per_sec=0.5))
    tok = srv.issue_tenant_token("acme-corp", "ada")["bearer_token"]
    srv.create_or_resume_session(tok, "sess-mcp-2")
    res = srv.stream_agent_turn(tok, "sess-mcp-2", "Audit INV-8842")
    assert res["http_status"] == 200
    assert res["headers"]["X-Accel-Buffering"] == "no"
    assert res["events_emitted"] == 8
    assert len(res["checkpoint_sha256"]) == 64


def test_11_mcp_audit_checkpoint_and_cross_tenant_block(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(srv, "_store", SessionStore(tmp_path / "mcp3.db"))
    t_acme = srv.issue_tenant_token("acme-corp", "ada")["bearer_token"]
    t_globex = srv.issue_tenant_token("globex-inc", "mallory")["bearer_token"]
    srv.create_or_resume_session(t_acme, "sess-mcp-3")
    srv.stream_agent_turn(t_acme, "sess-mcp-3", "Check refund")
    audit = srv.audit_session_checkpoint(t_acme, "sess-mcp-3")
    assert audit["reopened_from_disk"] is True
    assert audit["tamper_check"] == "VERIFIED"
    denied = srv.audit_session_checkpoint(t_globex, "sess-mcp-3")
    assert denied["http_status"] == 403


def test_12_fastapi_live_sse_endpoint_and_auth(tmp_path: Path, monkeypatch):
    async def _fast_sleep(_): return None
    monkeypatch.setattr(wb.asyncio, "sleep", _fast_sleep)
    monkeypatch.setattr(wb, "DB_PATH", tmp_path / "wb.db")
    monkeypatch.setattr(wb, "store", SessionStore(tmp_path / "wb.db"))
    monkeypatch.setattr(wb, "limiter", TenantRateLimiter(capacity=5, refill_per_sec=1.0))
    client = TestClient(wb.app)
    assert client.get("/").status_code == 200
    assert client.get("/api/sessions/sess-x/audit").status_code == 401
    tok = client.post("/api/auth/token", json={"tenant_id": "acme-corp", "user_id": "ada"}).json()["bearer_token"]
    r = client.get(f"/api/sessions/sess-http-1/stream?prompt=Audit&token={tok}")
    assert r.status_code == 200
    assert r.headers["x-accel-buffering"] == "no"
    assert "event: tool_call" in r.text and "event: checkpoint" in r.text
