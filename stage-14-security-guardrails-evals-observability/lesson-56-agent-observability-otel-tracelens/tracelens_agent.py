#!/usr/bin/env python3
"""TraceLens — Deterministic Production Agent Observability MCP Server (Port 8056).

Course: Agentic AI Engineer: The Complete AI Agents & MCP Course (Stage 14 Finale, Lesson 56)
Instructor: Emmanuel Corels (Emmanuel Corels Academy)

Provides 4 pure-Python deterministic FastMCP tools:
  1. ingest_otel_span_tree     — W3C trace/span validation, GenAI semantic conventions & PII redaction
  2. analyze_cost_and_latency  — Per-model USD pricing, P50/P95/P99 latency & runaway-retry anomaly detection
  3. replay_incident_trace     — Deterministic incident-vs-baseline timeline diff & root-cause diagnosis
  4. export_slo_audit_report   — Tamper-evident SHA-256 hash-chained SLO receipt with idempotent run_key
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP("tracelens")

# Per-1K token pricing (USD) for deterministic offline cost accounting
MODEL_PRICING_PER_1K: dict[str, dict[str, float]] = {
    "gpt-4o": {"input": 0.0050, "output": 0.0150},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "claude-3-5-sonnet": {"input": 0.0030, "output": 0.0150},
    "grok-3-mini": {"input": 0.0003, "output": 0.0005},
}

PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED_EMAIL]"),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    ("bearer", re.compile(r"Bearer\s+[A-Za-z0-9._-]{8,}", re.IGNORECASE), "Bearer [REDACTED_TOKEN]"),
    ("card", re.compile(r"\b(?:\d{4}[- ]?){3}\d{4}\b"), "[REDACTED_CARD]"),
]

TRACE_STORE: dict[str, dict[str, Any]] = {}
AUDIT_LEDGER: list[dict[str, Any]] = []
IDEMPOTENCY_INDEX: dict[str, dict[str, Any]] = {}


def reset_state() -> None:
    """Clear in-memory traces and ledger for clean deterministic test runs."""
    TRACE_STORE.clear()
    AUDIT_LEDGER.clear()
    IDEMPOTENCY_INDEX.clear()


def _redact_pii(value: Any) -> tuple[Any, int]:
    """Recursively redact sensitive PII/secrets from span attributes."""
    if isinstance(value, str):
        redactions = 0
        out = value
        for _, pat, repl in PII_PATTERNS:
            out, count = pat.subn(repl, out)
            redactions += count
        return out, redactions
    if isinstance(value, dict):
        total = 0
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            cv, c = _redact_pii(v)
            cleaned[k] = cv
            total += c
        return cleaned, total
    if isinstance(value, list):
        total = 0
        cleaned_list = []
        for item in value:
            ci, c = _redact_pii(item)
            cleaned_list.append(ci)
            total += c
        return cleaned_list, total
    return value, 0


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(float(ordered[idx]), 2)


def _span_cost_usd(span: dict[str, Any]) -> float:
    attrs = span.get("attributes", {})
    model = attrs.get("gen_ai.request.model", "")
    rates = MODEL_PRICING_PER_1K.get(model)
    if not rates:
        return 0.0
    in_tok = int(attrs.get("gen_ai.usage.input_tokens", 0))
    out_tok = int(attrs.get("gen_ai.usage.output_tokens", 0))
    return round((in_tok / 1000.0) * rates["input"] + (out_tok / 1000.0) * rates["output"], 6)


def get_healthy_baseline_spans() -> list[dict[str, Any]]:
    """Return a clean 6-span healthy support-agent OpenTelemetry trace."""
    return [
        {
            "span_id": "a100000000000001",
            "parent_span_id": None,
            "name": "agent.support_triage",
            "kind": "SERVER",
            "start_ms": 0,
            "duration_ms": 640,
            "status": "OK",
            "attributes": {
                "gen_ai.system": "openai",
                "gen_ai.operation.name": "invoke_agent",
                "agent.ticket_id": "TKT-9041",
            },
        },
        {
            "span_id": "a100000000000002",
            "parent_span_id": "a100000000000001",
            "name": "llm.plan_step",
            "kind": "CLIENT",
            "start_ms": 18,
            "duration_ms": 195,
            "status": "OK",
            "attributes": {
                "gen_ai.system": "openai",
                "gen_ai.request.model": "gpt-4o-mini",
                "gen_ai.usage.input_tokens": 520,
                "gen_ai.usage.output_tokens": 110,
            },
        },
        {
            "span_id": "a100000000000003",
            "parent_span_id": "a100000000000001",
            "name": "tool.kb_vector_search",
            "kind": "CLIENT",
            "start_ms": 220,
            "duration_ms": 115,
            "status": "OK",
            "attributes": {
                "mcp.tool.name": "kb_vector_search",
                "retry.attempt": 0,
                "db.results_count": 4,
            },
        },
        {
            "span_id": "a100000000000004",
            "parent_span_id": "a100000000000001",
            "name": "tool.policy_guard_check",
            "kind": "INTERNAL",
            "start_ms": 342,
            "duration_ms": 28,
            "status": "OK",
            "attributes": {
                "mcp.tool.name": "policy_guard_check",
                "guardrail.decision": "ALLOW",
            },
        },
        {
            "span_id": "a100000000000005",
            "parent_span_id": "a100000000000001",
            "name": "llm.synthesize_reply",
            "kind": "CLIENT",
            "start_ms": 380,
            "duration_ms": 225,
            "status": "OK",
            "attributes": {
                "gen_ai.system": "openai",
                "gen_ai.request.model": "gpt-4o",
                "gen_ai.usage.input_tokens": 1190,
                "gen_ai.usage.output_tokens": 320,
            },
        },
        {
            "span_id": "a100000000000006",
            "parent_span_id": "a100000000000001",
            "name": "eval.post_response_check",
            "kind": "INTERNAL",
            "start_ms": 612,
            "duration_ms": 24,
            "status": "OK",
            "attributes": {
                "eval.faithfulness": 0.97,
                "eval.passed": True,
            },
        },
    ]


def get_incident_runaway_spans() -> list[dict[str, Any]]:
    """Return the 3 AM runaway retry + token-burn incident trace (with raw PII to prove redaction)."""
    spans: list[dict[str, Any]] = [
        {
            "span_id": "b200000000000001",
            "parent_span_id": None,
            "name": "agent.support_triage",
            "kind": "SERVER",
            "start_ms": 0,
            "duration_ms": 14820,
            "status": "ERROR",
            "attributes": {
                "gen_ai.system": "openai",
                "gen_ai.operation.name": "invoke_agent",
                "agent.ticket_id": "TKT-9042",
                "customer.note": "Contact sara.connor@acme-corp.io or SSN 123-45-6789 immediately",
            },
        },
        {
            "span_id": "b200000000000002",
            "parent_span_id": "b200000000000001",
            "name": "llm.plan_step",
            "kind": "CLIENT",
            "start_ms": 20,
            "duration_ms": 280,
            "status": "OK",
            "attributes": {
                "gen_ai.system": "openai",
                "gen_ai.request.model": "gpt-4o",
                "gen_ai.usage.input_tokens": 1400,
                "gen_ai.usage.output_tokens": 220,
            },
        },
    ]
    t = 320
    for attempt in range(1, 7):
        spans.append(
            {
                "span_id": f"b20000000000010{attempt}",
                "parent_span_id": "b200000000000001",
                "name": "tool.kb_vector_search",
                "kind": "CLIENT",
                "start_ms": t,
                "duration_ms": 1180 + attempt * 140,
                "status": "ERROR",
                "attributes": {
                    "mcp.tool.name": "kb_vector_search",
                    "retry.attempt": attempt,
                    "http.status_code": 429,
                    "error.message": f"429 Too Many Requests (attempt {attempt}/6)",
                    "auth.header": "Bearer demo_redacted_placeholder_99887766",
                },
            }
        )
        t += 1200 + attempt * 140
        in_tok = 3200 + attempt * 850
        out_tok = 340 + attempt * 40
        spans.append(
            {
                "span_id": f"b20000000000020{attempt}",
                "parent_span_id": "b200000000000001",
                "name": f"llm.retry_replan_{attempt}",
                "kind": "CLIENT",
                "start_ms": t,
                "duration_ms": 620 + attempt * 85,
                "status": "OK",
                "attributes": {
                    "gen_ai.system": "openai",
                    "gen_ai.request.model": "gpt-4o",
                    "gen_ai.usage.input_tokens": in_tok,
                    "gen_ai.usage.output_tokens": out_tok,
                    "retry.attempt": attempt,
                },
            }
        )
        t += 650 + attempt * 85
    return spans


@mcp.tool()
def ingest_otel_span_tree(
    trace_id: str,
    service_name: str,
    spans: list[dict[str, Any]],
    environment: str = "production",
) -> dict[str, Any]:
    """Ingest an OpenTelemetry span tree with W3C hierarchy validation and automatic PII redaction."""
    if not trace_id or not spans:
        raise ValueError("trace_id and non-empty spans are required")

    span_ids = {s["span_id"] for s in spans}
    roots = [s for s in spans if not s.get("parent_span_id")]
    if len(roots) != 1:
        raise ValueError(f"Expected exactly 1 root span, found {len(roots)}")

    sanitized_spans: list[dict[str, Any]] = []
    total_redactions = 0
    total_input_tokens = 0
    total_output_tokens = 0
    error_spans = 0

    for sp in spans:
        parent = sp.get("parent_span_id")
        if parent is not None and parent not in span_ids:
            raise ValueError(f"Orphan span {sp['span_id']} references missing parent {parent}")
        clean_attrs, red_count = _redact_pii(sp.get("attributes", {}))
        total_redactions += red_count
        in_tok = int(clean_attrs.get("gen_ai.usage.input_tokens", 0))
        out_tok = int(clean_attrs.get("gen_ai.usage.output_tokens", 0))
        total_input_tokens += in_tok
        total_output_tokens += out_tok
        if sp.get("status") == "ERROR":
            error_spans += 1

        enriched = {
            **sp,
            "attributes": clean_attrs,
            "cost_usd": _span_cost_usd({**sp, "attributes": clean_attrs}),
            "pii_redacted_count": red_count,
        }
        sanitized_spans.append(enriched)

    root_span = next(s for s in sanitized_spans if not s.get("parent_span_id"))
    trace_record = {
        "trace_id": trace_id,
        "service_name": service_name,
        "environment": environment,
        "span_count": len(sanitized_spans),
        "error_span_count": error_spans,
        "root_duration_ms": float(root_span["duration_ms"]),
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "total_tokens": total_input_tokens + total_output_tokens,
        "pii_redacted_fields": total_redactions,
        "trace_status": "ERROR" if error_spans > 0 else "OK",
        "spans": sanitized_spans,
    }
    TRACE_STORE[trace_id] = trace_record
    return {
        "trace_id": trace_id,
        "service_name": service_name,
        "environment": environment,
        "span_count": trace_record["span_count"],
        "error_span_count": error_spans,
        "root_duration_ms": trace_record["root_duration_ms"],
        "total_tokens": trace_record["total_tokens"],
        "pii_redacted_fields": total_redactions,
        "trace_status": trace_record["trace_status"],
    }


@mcp.tool()
def analyze_cost_and_latency(
    trace_id: str,
    latency_slo_ms: float = 3000.0,
    cost_budget_usd: float = 0.08,
    projected_batch_calls: int = 1729,
) -> dict[str, Any]:
    """Compute per-model USD cost, P50/P95/P99 latency, and detect runaway-retry or token-burn anomalies."""
    trace = TRACE_STORE.get(trace_id)
    if not trace:
        raise ValueError(f"Unknown trace_id: {trace_id}")

    spans = trace["spans"]
    durations = [float(s["duration_ms"]) for s in spans]
    total_cost_usd = round(sum(float(s["cost_usd"]) for s in spans), 6)
    projected_batch_cost_usd = round(total_cost_usd * projected_batch_calls, 2)

    p50_ms = _percentile(durations, 50)
    p95_ms = _percentile(durations, 95)
    p99_ms = _percentile(durations, 99)

    anomalies: list[dict[str, Any]] = []
    retry_counts: dict[str, int] = {}
    for s in spans:
        attempt = int(s.get("attributes", {}).get("retry.attempt", 0))
        if attempt > 0 and s["name"].startswith("tool."):
            retry_counts[s["name"]] = max(retry_counts.get(s["name"], 0), attempt)

    for tool_name, max_retries in retry_counts.items():
        if max_retries >= 3:
            anomalies.append(
                {
                    "type": "RUNAWAY_RETRY_LOOP",
                    "severity": "CRITICAL",
                    "span_name": tool_name,
                    "detail": f"{tool_name} executed {max_retries} consecutive retries (HTTP 429) without circuit breaker",
                }
            )

    if total_cost_usd > cost_budget_usd:
        anomalies.append(
            {
                "type": "TOKEN_COST_SPIKE",
                "severity": "CRITICAL",
                "span_name": "agent.support_triage",
                "detail": f"Trace cost ${total_cost_usd:.4f} exceeds ${cost_budget_usd:.4f} budget (${projected_batch_cost_usd:.2f} projected over {projected_batch_calls} calls)",
            }
        )

    if p99_ms > latency_slo_ms:
        anomalies.append(
            {
                "type": "LATENCY_SLO_BREACH",
                "severity": "HIGH",
                "span_name": "agent.support_triage",
                "detail": f"P99 latency {p99_ms:.0f} ms exceeds {latency_slo_ms:.0f} ms SLO",
            }
        )

    child_spans = [s for s in spans if s.get("parent_span_id") is not None]
    top_latency_span = max(child_spans, key=lambda s: float(s["duration_ms"])) if child_spans else spans[0]
    top_cost_span = max(child_spans, key=lambda s: float(s["cost_usd"])) if child_spans else spans[0]

    slo_status = "BREACHED" if anomalies else "HEALTHY"
    return {
        "trace_id": trace_id,
        "slo_status": slo_status,
        "total_tokens": trace["total_tokens"],
        "total_input_tokens": trace["total_input_tokens"],
        "total_output_tokens": trace["total_output_tokens"],
        "total_cost_usd": total_cost_usd,
        "projected_batch_cost_usd": projected_batch_cost_usd,
        "p50_latency_ms": p50_ms,
        "p95_latency_ms": p95_ms,
        "p99_latency_ms": p99_ms,
        "max_tool_retries": max(retry_counts.values(), default=0),
        "anomaly_count": len(anomalies),
        "anomalies": anomalies,
        "top_latency_span": {
            "span_id": top_latency_span["span_id"],
            "name": top_latency_span["name"],
            "duration_ms": top_latency_span["duration_ms"],
        },
        "top_cost_span": {
            "span_id": top_cost_span["span_id"],
            "name": top_cost_span["name"],
            "cost_usd": top_cost_span["cost_usd"],
        },
    }


@mcp.tool()
def replay_incident_trace(
    incident_trace_id: str,
    baseline_trace_id: str = "tr-baseline-healthy-001",
) -> dict[str, Any]:
    """Deterministically replay an incident trace step-by-step against a healthy baseline and pinpoint root cause."""
    inc = TRACE_STORE.get(incident_trace_id)
    base = TRACE_STORE.get(baseline_trace_id)
    if not inc:
        raise ValueError(f"Incident trace not found: {incident_trace_id}")
    if not base:
        raise ValueError(f"Baseline trace not found: {baseline_trace_id}")

    inc_analysis = analyze_cost_and_latency(incident_trace_id)
    base_analysis = analyze_cost_and_latency(baseline_trace_id)

    token_multiplier = round(inc["total_tokens"] / max(1, base["total_tokens"]), 2)
    cost_multiplier = round(inc_analysis["total_cost_usd"] / max(0.000001, base_analysis["total_cost_usd"]), 2)
    latency_multiplier = round(inc_analysis["p99_latency_ms"] / max(1.0, base_analysis["p99_latency_ms"]), 2)

    timeline = []
    for idx, s in enumerate(inc["spans"], start=1):
        timeline.append(
            {
                "step": idx,
                "span_id": s["span_id"],
                "name": s["name"],
                "start_ms": s["start_ms"],
                "duration_ms": s["duration_ms"],
                "status": s["status"],
                "cost_usd": s["cost_usd"],
                "retry_attempt": int(s.get("attributes", {}).get("retry.attempt", 0)),
            }
        )

    first_error = next((s for s in inc["spans"] if s["status"] == "ERROR" and s.get("parent_span_id")), None)
    root_cause_span = first_error["name"] if first_error else "none"
    remediation = (
        f"Cap retries on {root_cause_span} at max_retries=2 with exponential backoff, "
        "add a circuit breaker on HTTP 429, and cap per-trace token budget at 8,000 tokens."
        if first_error
        else "Trace matches healthy baseline within SLO thresholds."
    )

    return {
        "incident_trace_id": incident_trace_id,
        "baseline_trace_id": baseline_trace_id,
        "span_delta": inc["span_count"] - base["span_count"],
        "token_delta": inc["total_tokens"] - base["total_tokens"],
        "token_multiplier": token_multiplier,
        "cost_delta_usd": round(inc_analysis["total_cost_usd"] - base_analysis["total_cost_usd"], 6),
        "cost_multiplier": cost_multiplier,
        "p99_latency_delta_ms": round(inc_analysis["p99_latency_ms"] - base_analysis["p99_latency_ms"], 2),
        "latency_multiplier": latency_multiplier,
        "root_cause_span": root_cause_span,
        "remediation": remediation,
        "replay_steps": len(timeline),
        "timeline": timeline,
    }


@mcp.tool()
def export_slo_audit_report(
    trace_id: str,
    run_key: str,
    operator: str = "oncall-sre",
) -> dict[str, Any]:
    """Export a tamper-evident SHA-256 hash-chained SLO & incident audit receipt with idempotency protection."""
    if run_key in IDEMPOTENCY_INDEX:
        existing = dict(IDEMPOTENCY_INDEX[run_key])
        existing["idempotent_replay"] = True
        return existing

    trace = TRACE_STORE.get(trace_id)
    if not trace:
        raise ValueError(f"Unknown trace_id: {trace_id}")

    analysis = analyze_cost_and_latency(trace_id)
    prev_hash = AUDIT_LEDGER[-1]["chain_hash"] if AUDIT_LEDGER else "0" * 64
    seq = len(AUDIT_LEDGER) + 1
    receipt_id = f"OBS-{seq:04d}-{trace_id[-6:].upper()}"

    payload = {
        "seq": seq,
        "receipt_id": receipt_id,
        "run_key": run_key,
        "trace_id": trace_id,
        "operator": operator,
        "slo_status": analysis["slo_status"],
        "total_tokens": analysis["total_tokens"],
        "total_cost_usd": analysis["total_cost_usd"],
        "p99_latency_ms": analysis["p99_latency_ms"],
        "anomaly_count": analysis["anomaly_count"],
        "pii_redacted_fields": trace["pii_redacted_fields"],
        "prev_hash": prev_hash,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    chain_hash = hashlib.sha256(canonical).hexdigest()

    record = {
        **payload,
        "chain_hash": chain_hash,
        "idempotent_replay": False,
    }
    AUDIT_LEDGER.append(record)
    IDEMPOTENCY_INDEX[run_key] = record
    return record


def seed_default_traces() -> None:
    """Seed the healthy baseline and 3 AM incident traces for workbench and CLI demos."""
    if "tr-baseline-healthy-001" not in TRACE_STORE:
        ingest_otel_span_tree(
            trace_id="tr-baseline-healthy-001",
            service_name="support-triage-agent",
            spans=get_healthy_baseline_spans(),
            environment="production",
        )
    if "tr-incident-3am-412" not in TRACE_STORE:
        ingest_otel_span_tree(
            trace_id="tr-incident-3am-412",
            service_name="support-triage-agent",
            spans=get_incident_runaway_spans(),
            environment="production",
        )


if __name__ == "__main__":
    seed_default_traces()
    mcp.run()
