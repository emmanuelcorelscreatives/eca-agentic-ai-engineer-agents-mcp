"""Quantitative Architecture Decision Advisor for Agent Frameworks."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

FrameworkKey = Literal["pure_python", "langgraph", "openai_agents_sdk", "crewai"]

FRAMEWORK_META: dict[FrameworkKey, dict] = {
    "pure_python": {
        "name": "Pure Python",
        "tagline": "Minimal httpx + Pydantic tool loop with zero framework lock-in",
        "best_for": "Ultra-low-latency microservices, edge workers, and deterministic single-agent loops",
        "tradeoff": "You own retries, state persistence, tracing, and multi-agent routing yourself",
        "scores": {
            "strict_latency": 10,
            "stateful_hitl": 3,
            "native_mcp_handoffs": 4,
            "role_based_team": 3,
            "minimal_dependencies": 10,
            "complex_branching": 4,
        },
    },
    "langgraph": {
        "name": "LangGraph",
        "tagline": "Explicit StateGraph with typed reducers, cycles, and durable checkpoints",
        "best_for": "Stateful workflows with human-in-the-loop approvals, retries, and cyclic branching",
        "tradeoff": "Higher boilerplate for simple linear tasks and steeper graph-state mental model",
        "scores": {
            "strict_latency": 7,
            "stateful_hitl": 10,
            "native_mcp_handoffs": 6,
            "role_based_team": 7,
            "minimal_dependencies": 5,
            "complex_branching": 10,
        },
    },
    "openai_agents_sdk": {
        "name": "OpenAI Agents SDK",
        "tagline": "Lightweight Python primitives: Agents, Handoffs, Guardrails, and native MCP",
        "best_for": "Fast production prototypes needing clean handoffs, guardrails, and native MCP tools",
        "tradeoff": "Less explicit cyclic graph control than LangGraph for complex durable state machines",
        "scores": {
            "strict_latency": 8,
            "stateful_hitl": 6,
            "native_mcp_handoffs": 10,
            "role_based_team": 7,
            "minimal_dependencies": 7,
            "complex_branching": 6,
        },
    },
    "crewai": {
        "name": "CrewAI",
        "tagline": "Role-based multi-agent crews with structured tasks and Pydantic outputs",
        "best_for": "Role-based research, content, and operations teams with sequential or hierarchical tasks",
        "tradeoff": "Heaviest cold-start import footprint and higher orchestration overhead per run",
        "scores": {
            "strict_latency": 3,
            "stateful_hitl": 6,
            "native_mcp_handoffs": 6,
            "role_based_team": 10,
            "minimal_dependencies": 2,
            "complex_branching": 6,
        },
    },
}

SCENARIO_PRESETS: dict[str, dict] = {
    "ultra_low_latency": {
        "label": "Ultra-Low-Latency Microservice",
        "weights": {
            "strict_latency": 5,
            "minimal_dependencies": 5,
            "stateful_hitl": 1,
            "native_mcp_handoffs": 1,
            "role_based_team": 0,
            "complex_branching": 1,
        },
    },
    "stateful_hitl_graph": {
        "label": "Stateful HITL Approval Graph",
        "weights": {
            "strict_latency": 2,
            "minimal_dependencies": 1,
            "stateful_hitl": 5,
            "native_mcp_handoffs": 2,
            "role_based_team": 2,
            "complex_branching": 5,
        },
    },
    "fast_mcp_handoffs": {
        "label": "Fast MCP & Handoff Service",
        "weights": {
            "strict_latency": 3,
            "minimal_dependencies": 3,
            "stateful_hitl": 2,
            "native_mcp_handoffs": 5,
            "role_based_team": 2,
            "complex_branching": 2,
        },
    },
    "role_based_ops_crew": {
        "label": "Role-Based Ops / Content Crew",
        "weights": {
            "strict_latency": 0,
            "minimal_dependencies": 0,
            "stateful_hitl": 1,
            "native_mcp_handoffs": 2,
            "role_based_team": 5,
            "complex_branching": 1,
        },
    },
}


class AdvisorRequest(BaseModel):
    strict_latency: int = Field(default=3, ge=0, le=5)
    stateful_hitl: int = Field(default=3, ge=0, le=5)
    native_mcp_handoffs: int = Field(default=3, ge=0, le=5)
    role_based_team: int = Field(default=3, ge=0, le=5)
    minimal_dependencies: int = Field(default=3, ge=0, le=5)
    complex_branching: int = Field(default=3, ge=0, le=5)


def recommend_framework(req: AdvisorRequest) -> dict:
    """Compute weighted scores across all 4 frameworks and return ranked advice."""
    weights = req.model_dump()
    total_w = max(sum(weights.values()), 1)
    ranked = []
    for key, meta in FRAMEWORK_META.items():
        raw = sum(meta["scores"][c] * w for c, w in weights.items())
        normalized = round((raw / (total_w * 10.0)) * 100.0, 1)
        ranked.append({
            "key": key,
            "name": meta["name"],
            "score": normalized,
            "tagline": meta["tagline"],
            "best_for": meta["best_for"],
            "tradeoff": meta["tradeoff"],
        })
    ranked.sort(key=lambda item: item["score"], reverse=True)
    winner = ranked[0]
    runner_up = ranked[1]
    return {
        "winner": winner,
        "runner_up": runner_up,
        "ranking": ranked,
        "weights": weights,
        "rationale": (
            f"{winner['name']} leads at {winner['score']}/100 "
            f"(+{round(winner['score'] - runner_up['score'], 1)} pts over {runner_up['name']}). "
            f"Best fit: {winner['best_for']}."
        ),
    }
