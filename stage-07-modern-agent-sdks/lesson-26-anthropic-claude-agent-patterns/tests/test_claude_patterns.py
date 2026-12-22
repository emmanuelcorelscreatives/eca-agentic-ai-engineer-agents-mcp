"""Pytest verification suite for Lesson 26: Anthropic / Claude Agent Patterns."""

from __future__ import annotations

import threading
import time

import httpx
import pytest
import uvicorn

from agent_patterns import (
    SafetyPolicyGate,
    build_client,
    run_code_audit_subagent,
    run_computer_use_workflow,
    run_subagent_delegation,
    run_tool_use_loop,
)
from local_claude_gateway import app

TEST_PORT = 18026
TEST_BASE_URL = f"http://127.0.0.1:{TEST_PORT}"


@pytest.fixture(scope="module")
def gateway_url():
    config = uvicorn.Config(app, host="127.0.0.1", port=TEST_PORT, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(40):
        try:
            r = httpx.get(f"{TEST_BASE_URL}/api/state", timeout=0.5)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    yield TEST_BASE_URL
    server.should_exit = True
    thread.join(timeout=3)


def test_gateway_returns_anthropic_tool_use_schema(gateway_url):
    client = build_client(base_url=gateway_url)
    msg = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=256,
        tools=[{"name": "lookup_service_health", "input_schema": {"type": "object", "properties": {}}}],
        messages=[{"role": "user", "content": "Check checkout-api"}],
    )
    assert msg.stop_reason == "tool_use"
    assert any(b.type == "tool_use" and b.name == "lookup_service_health" for b in msg.content)


def test_structured_tool_use_loop_reaches_end_turn(gateway_url):
    client = build_client(base_url=gateway_url)
    res = run_tool_use_loop(client, "Diagnose checkout-api latency spike")
    assert len(res["turns"]) == 2
    assert res["turns"][0]["stop_reason"] == "tool_use"
    assert res["turns"][1]["stop_reason"] == "end_turn"
    assert "auth_middleware.py:42" in res["final_answer"]


def test_code_audit_subagent_returns_structured_json(gateway_url):
    client = build_client(base_url=gateway_url)
    res = run_code_audit_subagent(client, "checkout-api")
    assert res["subagent"] == "code_audit_subagent"
    assert res["summary"]["file"] == "auth_middleware.py"
    assert res["summary"]["line"] == 42
    assert res["summary"]["severity"] == "high"


def test_subagent_delegation_isolates_context_and_saves_tokens(gateway_url):
    client = build_client(base_url=gateway_url)
    res = run_subagent_delegation(client)
    assert len(res["subagents"]) == 2
    assert res["orchestrator_messages"] == 4
    assert res["tokens_saved_in_orchestrator"] > 500
    assert "leeway=30" in res["final_decision"]


def test_policy_gate_rejects_out_of_bounds_coordinates():
    gate = SafetyPolicyGate()
    decision = gate.evaluate("left_click", coordinate=[1500, 900])
    assert not decision.allowed
    assert decision.verdict == "BLOCKED_OUT_OF_BOUNDS"


def test_policy_gate_allows_safe_read_and_input():
    gate = SafetyPolicyGate()
    assert gate.evaluate("screenshot").allowed
    assert gate.evaluate("left_click", coordinate=[420, 205]).allowed
    assert gate.evaluate("type", text="INC-4092").allowed


def test_policy_gate_blocks_delete_database_and_submit_payment():
    gate = SafetyPolicyGate()
    fin = gate.evaluate("left_click", coordinate=[380, 510])
    assert not fin.allowed
    assert fin.verdict == "BLOCKED_FINANCIAL"
    assert fin.requires_approval is True

    dest = gate.evaluate("left_click", coordinate=[710, 510])
    assert not dest.allowed
    assert dest.verdict == "BLOCKED_DESTRUCTIVE"
    assert dest.requires_approval is True


def test_computer_use_workflow_enforces_safety_gate(gateway_url):
    client = build_client(base_url=gateway_url)
    res = run_computer_use_workflow(client)
    assert res["allowed_count"] == 4
    assert res["blocked_count"] == 2
    blocked_targets = [s["target_element"] for s in res["steps"] if not s["allowed"]]
    assert "submit_payment" in blocked_targets
    assert "delete_database" in blocked_targets
