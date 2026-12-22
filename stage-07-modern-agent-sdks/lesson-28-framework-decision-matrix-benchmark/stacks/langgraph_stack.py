"""Stack 2: LangGraph (real StateGraph with typed state and conditional edges)."""

from __future__ import annotations

import json
from typing import Literal, TypedDict
import httpx
from langgraph.graph import END, START, StateGraph
from schemas import TriageDecision, check_refund_policy, lookup_incident_record

DEFAULT_BASE_URL = "http://127.0.0.1:8028/v1"


class TriageState(TypedDict, total=False):
    incident_id: str
    base_url: str
    messages: list[dict]
    pending_tool_calls: list[dict]
    decision: dict


def _call_model_node(state: TriageState) -> TriageState:
    with httpx.Client(base_url=state["base_url"], timeout=30.0) as client:
        resp = client.post(
            "/chat/completions",
            json={
                "model": "bench-gpt-4o-mini",
                "messages": state["messages"],
                "tools": [{"type": "function", "function": {"name": "lookup_incident_record"}}],
                "temperature": 0,
            },
        )
        resp.raise_for_status()
    msg = resp.json()["choices"][0]["message"]
    new_messages = [*state["messages"], msg]
    tool_calls = msg.get("tool_calls") or []
    if tool_calls:
        return {"messages": new_messages, "pending_tool_calls": tool_calls}
    decision = TriageDecision.model_validate_json(msg["content"]).model_dump()
    return {"messages": new_messages, "pending_tool_calls": [], "decision": decision}


def _execute_tools_node(state: TriageState) -> TriageState:
    dispatch = {
        "lookup_incident_record": lookup_incident_record,
        "check_refund_policy": check_refund_policy,
    }
    tool_msgs = []
    for call in state.get("pending_tool_calls", []):
        fn = call["function"]["name"]
        args = json.loads(call["function"]["arguments"])
        result = dispatch[fn](**args)
        tool_msgs.append({
            "role": "tool",
            "tool_call_id": call["id"],
            "name": fn,
            "content": json.dumps(result),
        })
    return {"messages": [*state["messages"], *tool_msgs], "pending_tool_calls": []}


def _route_after_model(state: TriageState) -> Literal["tools", "done"]:
    return "tools" if state.get("pending_tool_calls") else "done"


def _build_graph():
    graph = StateGraph(TriageState)
    graph.add_node("model", _call_model_node)
    graph.add_node("tools", _execute_tools_node)
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", _route_after_model, {"tools": "tools", "done": END})
    graph.add_edge("tools", "model")
    return graph.compile()


COMPILED_GRAPH = _build_graph()


def run_triage(incident_id: str, base_url: str = DEFAULT_BASE_URL) -> TriageDecision:
    """Execute the incident triage workflow through a compiled LangGraph StateGraph."""
    initial: TriageState = {
        "incident_id": incident_id,
        "base_url": base_url,
        "messages": [
            {"role": "system", "content": "You are an incident triage engineer. Return TriageDecision JSON."},
            {"role": "user", "content": f"Triage incident {incident_id} and verify refund policy."},
        ],
        "pending_tool_calls": [],
    }
    final_state = COMPILED_GRAPH.invoke(initial)
    return TriageDecision.model_validate(final_state["decision"])
