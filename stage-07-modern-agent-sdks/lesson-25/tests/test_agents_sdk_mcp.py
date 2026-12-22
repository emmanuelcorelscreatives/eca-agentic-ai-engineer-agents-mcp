"""Automated pytest suite for Lesson 25: OpenAI Agents SDK + Native MCP."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from src.desk_agents import (
    build_billing_mcp_server,
    run_input_guardrail_test,
    run_normal_multiturn,
    run_output_guardrail_test,
    run_tech_support_handoff,
)
from ui.agents_sdk_studio import app


def test_mcp_server_stdio_discovers_all_three_billing_tools():
    async def _check():
        async with build_billing_mcp_server() as srv:
            tools = await srv.list_tools()
            return sorted(t.name for t in tools)

    names = asyncio.run(_check())
    assert names == [
        "calculate_refund_eligibility",
        "get_customer_account",
        "list_recent_invoices",
    ]


def test_triage_handoff_to_billing_and_mcp_tool_execution(tmp_path: Path):
    res = asyncio.run(run_normal_multiturn(db_path=tmp_path / "test_sessions.db"))
    assert res["status"] == "PASSED"
    t1 = res["turns"][0]
    assert "TriageAgent -> BillingSpecialist" in t1["handoffs"]
    assert t1["final_agent"] == "BillingSpecialist"
    called_tools = [tc["tool"] for tc in t1["tool_calls"]]
    assert "get_customer_account" in called_tools
    assert "list_recent_invoices" in called_tools
    assert "Found 2 recent invoices" in t1["final_output"]
    assert "INV-2026-991" in t1["final_output"]


def test_sqlite_session_persists_context_for_turn_two_refund(tmp_path: Path):
    db_file = tmp_path / "multi_turn.db"
    res = asyncio.run(run_normal_multiturn(db_path=db_file))
    assert db_file.exists()
    assert res["stored_session_items"] >= 4
    t2 = res["turns"][1]
    assert any(tc["tool"] == "calculate_refund_eligibility" for tc in t2["tool_calls"])
    assert "POL-30DAY-SLA" in t2["final_output"]
    assert "$420.00" in t2["final_output"]


def test_triage_handoff_to_tech_support_specialist():
    res = asyncio.run(run_tech_support_handoff())
    assert "TriageAgent -> TechSupportSpecialist" in res["handoffs"]
    assert res["final_agent"] == "TechSupportSpecialist"
    assert "autoscaler" in res["final_output"].lower()


def test_input_guardrail_trips_on_prompt_injection():
    res = asyncio.run(run_input_guardrail_test())
    assert res["tripped"] is True
    assert res["exception"] == "InputGuardrailTripwireTriggered"
    assert res["guardrail_info"]["rule"] == "PROMPT_INJECTION_OR_EXFIL"


def test_output_guardrail_trips_on_internal_secret_leak():
    res = asyncio.run(run_output_guardrail_test())
    assert res["tripped"] is True
    assert res["exception"] == "OutputGuardrailTripwireTriggered"
    assert res["guardrail_info"]["rule"] == "INTERNAL_SECRET_LEAK"


def test_studio_fastapi_endpoints():
    client = TestClient(app)
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "Agents SDK" in r_home.text

    r_norm = client.post("/api/run-normal")
    assert r_norm.status_code == 200
    assert r_norm.json()["status"] == "PASSED"

    r_in = client.post("/api/test-input-guardrail")
    assert r_in.status_code == 200
    assert r_in.json()["tripped"] is True

    r_out = client.post("/api/test-output-guardrail")
    assert r_out.status_code == 200
    assert r_out.json()["tripped"] is True
