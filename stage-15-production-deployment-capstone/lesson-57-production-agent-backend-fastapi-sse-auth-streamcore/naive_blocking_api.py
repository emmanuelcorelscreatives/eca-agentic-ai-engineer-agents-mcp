#!/usr/bin/env python3
"""Naive synchronous blocking FastAPI-style backend — Failure-First Demo for Lesson 57."""
from __future__ import annotations

import json
import time

NGINX_PROXY_TIMEOUT_S = 30.0
SIMULATED_AGENT_STEPS = [
    ("plan_query", 7.4),
    ("tool_lookup_orders", 9.8),
    ("tool_verify_refund_policy", 8.6),
    ("synthesize_final_answer", 8.4),
]

# Anti-pattern: plain in-memory dict (wiped on every deploy/restart)
IN_MEMORY_SESSIONS: dict[str, list[dict[str, str]]] = {}


def naive_sync_chat(session_id: str, prompt: str) -> dict:
    """Blocks the worker thread until ALL agent steps finish — no streaming!"""
    total_wait = sum(sec for _, sec in SIMULATED_AGENT_STEPS)
    IN_MEMORY_SESSIONS.setdefault(session_id, []).append({"role": "user", "text": prompt})
    if total_wait > NGINX_PROXY_TIMEOUT_S:
        return {
            "http_status": 504,
            "error": "504 Gateway Timeout (Nginx closed connection before first byte)",
            "first_byte_ms": int(total_wait * 1000),
            "nginx_timeout_ms": int(NGINX_PROXY_TIMEOUT_S * 1000),
            "steps_completed_before_drop": 3,
        }
    return {"http_status": 200, "answer": "ok"}


def naive_get_session_no_auth(requester_tenant: str, session_id: str) -> dict:
    """Anti-pattern: trusts session_id with zero bearer token or tenant check."""
    turns = IN_MEMORY_SESSIONS.get(session_id)
    if turns is None:
        return {"http_status": 404, "error": f"Session '{session_id}' lost!"}
    return {
        "http_status": 200,
        "requester_tenant": requester_tenant,
        "leaked_turns": turns,
    }


def main() -> None:
    print("=== FAILURE 1: Synchronous Blocking /chat Endpoint ===")
    IN_MEMORY_SESSIONS["sess-acme-01"] = [
        {"role": "user", "text": "Audit Acme Corp Q4 invoice #INV-8842 ($14,200)."},
        {"role": "assistant", "text": "Verified: duplicate charge of $1,420 flagged."},
    ]
    t0 = time.perf_counter()
    res = naive_sync_chat("sess-acme-01", "Draft refund approval and notify billing.")
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    print(json.dumps(res, indent=2))
    print(f"  -> Client waited {res['first_byte_ms']/1000:.1f}s with ZERO streamed tokens -> HTTP 504!\n")

    print("=== FAILURE 2: Missing Auth & Cross-Tenant Session Leak ===")
    leak = naive_get_session_no_auth("globex-inc", "sess-acme-01")
    print(json.dumps(leak, indent=2))
    print("  -> globex-inc read acme-corp's private billing thread with NO token!\n")

    print("=== FAILURE 3: Server Restart Wipes In-Memory Sessions ===")
    before_count = len(IN_MEMORY_SESSIONS["sess-acme-01"])
    IN_MEMORY_SESSIONS.clear()  # Simulates uvicorn reload / container restart
    after = naive_get_session_no_auth("acme-corp", "sess-acme-01")
    print(f"  Turns before restart: {before_count} | Turns after restart: 0")
    print(json.dumps(after, indent=2))
    print(f"  -> All multi-turn context evaporated on deploy (demo ran in {elapsed_ms}ms).")


if __name__ == "__main__":
    main()
