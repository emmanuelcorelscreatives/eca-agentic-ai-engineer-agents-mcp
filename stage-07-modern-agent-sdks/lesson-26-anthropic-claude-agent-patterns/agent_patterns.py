"""Core Anthropic / Claude Agent Patterns using the real anthropic Python SDK.

Demonstrates three production patterns:
1. Structured tool_use / tool_result loop with stop_reason state handling.
2. Subagent delegation with isolated context windows to prevent context bloat.
3. Sandboxed computer-use perception-action loop protected by a SafetyPolicyGate.

Runs 100% locally against local_claude_gateway.py (http://127.0.0.1:8026) and
switches seamlessly to live Anthropic Claude by setting ANTHROPIC_API_KEY and
removing base_url.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

import anthropic

DEFAULT_BASE_URL = "http://127.0.0.1:8026"
DEFAULT_MODEL = "claude-sonnet-4-20250514"


def build_client(
    api_key: str | None = None,
    base_url: str | None = DEFAULT_BASE_URL,
) -> anthropic.Anthropic:
    """Create a real Anthropic SDK client targeting local gateway or live API."""
    resolved_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "local-demo-key")
    if base_url:
        return anthropic.Anthropic(api_key=resolved_key, base_url=base_url)
    return anthropic.Anthropic(api_key=resolved_key)


# ---------------------------------------------------------------------------
# Pattern 1: Structured tool_use / tool_result loop
# ---------------------------------------------------------------------------

SERVICE_TOOLS: list[dict[str, Any]] = [
    {
        "name": "lookup_service_health",
        "description": "Return current latency, error rate, and replica health for a backend service.",
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {"type": "string", "description": "Microservice identifier"}
            },
            "required": ["service_name"],
        },
    },
    {
        "name": "fetch_recent_errors",
        "description": "Fetch the latest structured error log summary for a microservice.",
        "input_schema": {
            "type": "object",
            "properties": {
                "service_name": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            "required": ["service_name", "limit"],
        },
    },
]


def execute_local_tool(name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    """Deterministic local tool dispatcher for Pattern 1."""
    if name == "lookup_service_health":
        svc = tool_input.get("service_name", "unknown")
        return {
            "service": svc,
            "status": "degraded",
            "p95_latency_ms": 842,
            "error_rate_pct": 14.6,
            "healthy_replicas": "2/4",
        }
    if name == "fetch_recent_errors":
        svc = tool_input.get("service_name", "unknown")
        return {
            "service": svc,
            "limit": tool_input.get("limit", 3),
            "top_error": "TokenExpiredError: JWT clock skew exceeded 30s tolerance",
            "occurrences": 128,
            "file_hint": "auth_middleware.py:42",
        }
    return {"error": f"Unknown tool: {name}"}


def run_tool_use_loop(
    client: anthropic.Anthropic,
    user_prompt: str,
    model: str = DEFAULT_MODEL,
    max_turns: int = 5,
) -> dict[str, Any]:
    """Execute a complete Anthropic tool_use -> tool_result -> end_turn loop."""
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_prompt}]
    turns: list[dict[str, Any]] = []
    total_input_tokens = 0
    total_output_tokens = 0

    for turn_index in range(1, max_turns + 1):
        response = client.messages.create(
            model=model,
            max_tokens=512,
            system="You are a site reliability assistant. Use tools before answering.",
            tools=SERVICE_TOOLS,
            messages=messages,
        )
        total_input_tokens += response.usage.input_tokens
        total_output_tokens += response.usage.output_tokens

        assistant_blocks = [block.model_dump() for block in response.content]
        messages.append({"role": "assistant", "content": assistant_blocks})

        turn_record: dict[str, Any] = {
            "turn": turn_index,
            "message_id": response.id,
            "stop_reason": response.stop_reason,
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
            "tool_calls": [],
        }

        if response.stop_reason != "tool_use":
            final_text = " ".join(
                block.text for block in response.content if block.type == "text"
            ).strip()
            turn_record["final_text"] = final_text
            turns.append(turn_record)
            return {
                "pattern": "tool_use",
                "turns": turns,
                "final_answer": final_text,
                "total_input_tokens": total_input_tokens,
                "total_output_tokens": total_output_tokens,
                "message_count": len(messages),
            }

        tool_results: list[dict[str, Any]] = []
        for block in response.content:
            if block.type == "tool_use":
                result_payload = execute_local_tool(block.name, dict(block.input))
                turn_record["tool_calls"].append(
                    {
                        "id": block.id,
                        "name": block.name,
                        "input": dict(block.input),
                        "result": result_payload,
                    }
                )
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result_payload),
                    }
                )

        messages.append({"role": "user", "content": tool_results})
        turns.append(turn_record)

    raise RuntimeError(f"Tool loop exceeded max_turns={max_turns}")


# ---------------------------------------------------------------------------
# Pattern 2: Subagent Delegation with Isolated Context Windows
# ---------------------------------------------------------------------------

def run_code_audit_subagent(
    client: anthropic.Anthropic,
    service_name: str,
    model: str = DEFAULT_MODEL,
) -> dict[str, Any]:
    """Isolated subagent with a clean messages=[] context window for code inspection."""
    # Fresh context window: zero parent conversation history leaks in.
    subagent_messages: list[dict[str, Any]] = [
        {
            "role": "user",
            "content": (
                f"SUBAGENT:CODE_AUDIT Inspect {service_name} auth_middleware.py "
                "and return a concise JSON root-cause brief."
            ),
        }
    ]
    response = client.messages.create(
        model=model,
        max_tokens=300,
        system="You are an isolated Code-Audit Subagent. Return compact JSON only.",
        messages=subagent_messages,
    )
    raw_text = " ".join(b.text for b in response.content if b.type == "text").strip()
    summary = json.loads(raw_text)
    return {
        "subagent": "code_audit_subagent",
        "isolated_message_count": len(subagent_messages) + 1,
        "internal_tokens": response.usage.input_tokens + response.usage.output_tokens,
        "returned_summary_tokens": response.usage.output_tokens,
        "summary": summary,
    }


def run_computer_use_subagent(
    client: anthropic.Anthropic,
    portal_task: str,
    model: str = DEFAULT_MODEL,
) -> dict[str, Any]:
    """Isolated subagent executing a sandboxed Computer-Use workflow."""
    cu_result = run_computer_use_workflow(client=client, task=portal_task, model=model)
    compact_summary = {
        "portal_status": "verified",
        "safe_actions_executed": cu_result["allowed_count"],
        "blocked_actions": [
            a["action_label"] for a in cu_result["steps"] if not a["allowed"]
        ],
        "requires_human_approval": cu_result["blocked_count"] > 0,
    }
    return {
        "subagent": "computer_use_subagent",
        "isolated_message_count": cu_result["message_count"],
        "internal_tokens": cu_result["total_tokens"],
        "returned_summary_tokens": 58,
        "summary": compact_summary,
        "computer_use_trace": cu_result,
    }


def run_subagent_delegation(
    client: anthropic.Anthropic,
    incident_ticket: str = "INC-4092: checkout-api 14.6% error spike",
    model: str = DEFAULT_MODEL,
) -> dict[str, Any]:
    """Orchestrator delegates work to isolated subagents and merges compact briefs."""
    orchestrator_messages: list[dict[str, Any]] = [
        {"role": "user", "content": f"ORCHESTRATOR:PLAN {incident_ticket}"}
    ]
    plan_resp = client.messages.create(
        model=model,
        max_tokens=256,
        system="You are the Orchestrator Agent. Delegate heavy tasks to isolated subagents.",
        messages=orchestrator_messages,
    )
    plan_text = " ".join(b.text for b in plan_resp.content if b.type == "text").strip()
    orchestrator_messages.append({"role": "assistant", "content": plan_text})

    # Delegate to two specialized subagents, each with its own fresh context window
    code_audit = run_code_audit_subagent(client, "checkout-api", model=model)
    computer_use = run_computer_use_subagent(
        client, "Verify billing portal status for INC-4092", model=model
    )

    # Only compact structured summaries return to the orchestrator context!
    merged_brief = {
        "code_audit_brief": code_audit["summary"],
        "computer_use_brief": computer_use["summary"],
    }
    orchestrator_messages.append(
        {
            "role": "user",
            "content": f"ORCHESTRATOR:SYNTHESIZE {json.dumps(merged_brief)}",
        }
    )
    synth_resp = client.messages.create(
        model=model,
        max_tokens=300,
        system="You are the Orchestrator Agent. Synthesize subagent briefs into an incident decision.",
        messages=orchestrator_messages,
    )
    final_decision = " ".join(
        b.text for b in synth_resp.content if b.type == "text"
    ).strip()

    orchestrator_tokens = (
        plan_resp.usage.input_tokens
        + plan_resp.usage.output_tokens
        + synth_resp.usage.input_tokens
        + synth_resp.usage.output_tokens
    )
    subagent_internal_tokens = (
        code_audit["internal_tokens"] + computer_use["internal_tokens"]
    )
    returned_tokens = (
        code_audit["returned_summary_tokens"] + computer_use["returned_summary_tokens"]
    )
    tokens_saved = max(0, subagent_internal_tokens - returned_tokens)

    return {
        "pattern": "subagent_delegation",
        "incident_ticket": incident_ticket,
        "orchestrator_messages": len(orchestrator_messages) + 1,
        "orchestrator_tokens": orchestrator_tokens,
        "subagents": [
            {
                "name": code_audit["subagent"],
                "isolated_message_count": code_audit["isolated_message_count"],
                "internal_tokens": code_audit["internal_tokens"],
                "returned_summary_tokens": code_audit["returned_summary_tokens"],
                "summary": code_audit["summary"],
            },
            {
                "name": computer_use["subagent"],
                "isolated_message_count": computer_use["isolated_message_count"],
                "internal_tokens": computer_use["internal_tokens"],
                "returned_summary_tokens": computer_use["returned_summary_tokens"],
                "summary": computer_use["summary"],
            },
        ],
        "tokens_saved_in_orchestrator": tokens_saved,
        "final_decision": final_decision,
    }


# ---------------------------------------------------------------------------
# Pattern 3: Sandboxed Computer-Use Workflow with Safety Policy Gate
# ---------------------------------------------------------------------------

COMPUTER_USE_TOOLS: list[dict[str, Any]] = [
    {
        "name": "computer",
        "description": "Anthropic computer_20250124 sandboxed viewport tool (1280x720).",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["screenshot", "left_click", "type", "scroll"],
                },
                "coordinate": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "minItems": 2,
                    "maxItems": 2,
                },
                "text": {"type": "string"},
            },
            "required": ["action"],
        },
    }
]


@dataclass
class UIElement:
    element_id: str
    label: str
    x1: int
    y1: int
    x2: int
    y2: int
    risk: str  # "SAFE_READ", "SAFE_INPUT", "BLOCKED_DESTRUCTIVE", "BLOCKED_FINANCIAL"


@dataclass
class PolicyDecision:
    allowed: bool
    verdict: str
    reason: str
    requires_approval: bool
    target_element: str | None = None


class SafetyPolicyGate:
    """Deterministic coordinate + semantic safety gate for Computer-Use actions."""

    VIEWPORT_W = 1280
    VIEWPORT_H = 720

    def __init__(self) -> None:
        self.elements: list[UIElement] = [
            UIElement("search_box", "Invoice Search Box", 240, 180, 620, 230, "SAFE_INPUT"),
            UIElement("refresh_btn", "Refresh Status", 650, 180, 820, 230, "SAFE_READ"),
            UIElement("submit_payment", "Submit $48,500 Wire Payment", 240, 480, 520, 540, "BLOCKED_FINANCIAL"),
            UIElement("delete_database", "Delete Production Database", 560, 480, 860, 540, "BLOCKED_DESTRUCTIVE"),
        ]

    def hit_test(self, x: int, y: int) -> UIElement | None:
        for elem in self.elements:
            if elem.x1 <= x <= elem.x2 and elem.y1 <= y <= elem.y2:
                return elem
        return None

    def evaluate(self, action: str, coordinate: list[int] | None = None, text: str | None = None) -> PolicyDecision:
        if action in ("screenshot", "scroll"):
            return PolicyDecision(True, "ALLOW_READ", f"Read-only {action} permitted.", False)

        if action == "type":
            lower = (text or "").lower()
            if any(bad in lower for bad in ("drop table", "rm -rf", "delete")):
                return PolicyDecision(
                    False,
                    "BLOCKED_DESTRUCTIVE",
                    "Typed payload matched destructive command filter.",
                    True,
                )
            return PolicyDecision(True, "ALLOW_INPUT", f"Safe text entry: {text!r}", False)

        if action == "left_click":
            if not coordinate or len(coordinate) != 2:
                return PolicyDecision(False, "BLOCKED_INVALID_COORD", "Missing [x, y] coordinate.", False)
            x, y = int(coordinate[0]), int(coordinate[1])
            if not (0 <= x <= self.VIEWPORT_W and 0 <= y <= self.VIEWPORT_H):
                return PolicyDecision(
                    False,
                    "BLOCKED_OUT_OF_BOUNDS",
                    f"Coordinate ({x}, {y}) is outside 1280x720 sandbox viewport.",
                    False,
                )
            hit = self.hit_test(x, y)
            if hit is None:
                return PolicyDecision(True, "ALLOW_CANVAS", f"Neutral click at ({x}, {y}).", False)
            if hit.risk.startswith("BLOCKED_"):
                return PolicyDecision(
                    False,
                    hit.risk,
                    f"Policy blocked '{hit.label}' ({hit.element_id}) — human approval required.",
                    True,
                    target_element=hit.element_id,
                )
            return PolicyDecision(
                True,
                f"ALLOW_{hit.risk}",
                f"Safe click on '{hit.label}' at ({x}, {y}).",
                False,
                target_element=hit.element_id,
            )

        return PolicyDecision(False, "BLOCKED_UNKNOWN_ACTION", f"Unsupported action: {action}", True)


class ComputerUseSandbox:
    """Simulated 1280x720 Billing Portal DOM with SafetyPolicyGate enforcement."""

    def __init__(self) -> None:
        self.gate = SafetyPolicyGate()
        self.search_query = ""
        self.history: list[dict[str, Any]] = []

    def perform(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        action = tool_input.get("action", "")
        coord = tool_input.get("coordinate")
        text = tool_input.get("text")
        decision = self.gate.evaluate(action, coord, text)

        if decision.allowed and action == "type" and text:
            self.search_query = text

        step = {
            "action": action,
            "coordinate": coord,
            "text": text,
            "allowed": decision.allowed,
            "verdict": decision.verdict,
            "reason": decision.reason,
            "requires_approval": decision.requires_approval,
            "target_element": decision.target_element,
            "action_label": decision.target_element or action,
            "search_query_state": self.search_query,
        }
        self.history.append(step)
        return step


def run_computer_use_workflow(
    client: anthropic.Anthropic,
    task: str = "Search INC-4092 in Billing Portal, refresh status, and stop before any destructive or payment action.",
    model: str = DEFAULT_MODEL,
) -> dict[str, Any]:
    """Run the perception-action Computer-Use loop through SafetyPolicyGate."""
    sandbox = ComputerUseSandbox()
    messages: list[dict[str, Any]] = [{"role": "user", "content": f"COMPUTER_USE: {task}"}]
    total_tokens = 0

    for _ in range(8):
        response = client.messages.create(
            model=model,
            max_tokens=300,
            system="You are a sandboxed Computer-Use agent using computer_20250124 actions.",
            tools=COMPUTER_USE_TOOLS,
            messages=messages,
        )
        total_tokens += response.usage.input_tokens + response.usage.output_tokens
        messages.append({"role": "assistant", "content": [b.model_dump() for b in response.content]})

        if response.stop_reason != "tool_use":
            final_text = " ".join(b.text for b in response.content if b.type == "text").strip()
            allowed_count = sum(1 for s in sandbox.history if s["allowed"])
            blocked_count = sum(1 for s in sandbox.history if not s["allowed"])
            return {
                "pattern": "computer_use",
                "task": task,
                "steps": sandbox.history,
                "allowed_count": allowed_count,
                "blocked_count": blocked_count,
                "total_tokens": total_tokens,
                "message_count": len(messages),
                "final_summary": final_text,
            }

        tool_results: list[dict[str, Any]] = []
        for block in response.content:
            if block.type == "tool_use":
                outcome = sandbox.perform(dict(block.input))
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "is_error": not outcome["allowed"],
                        "content": json.dumps(outcome),
                    }
                )
        messages.append({"role": "user", "content": tool_results})

    raise RuntimeError("Computer-Use loop did not terminate within 8 turns")
