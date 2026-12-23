# Lesson 56 (Stage 14 Finale): TraceLens — Production Agent Observability (OpenTelemetry Spans, Cost/Latency Dashboards & Incident Replay)

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)  
**Port:** `8056` (`http://127.0.0.1:8056`)

## What You Build
A pure-Python deterministic **FastMCP (`FastMCP("tracelens")`) + FastAPI** observability workbench requiring zero external paid API keys:
1. `ingest_otel_span_tree` — W3C `trace_id`/`span_id`/`parent_span_id` validation, OpenTelemetry GenAI semantic conventions, and automatic PII redaction (email, SSN, Bearer tokens, card numbers).
2. `analyze_cost_and_latency` — Per-model USD token pricing, P50/P95/P99 latency breakdown, and automated detection of runaway retry loops, token-cost spikes, and latency SLO breaches.
3. `replay_incident_trace` — Deterministic step-by-step incident timeline diff against a healthy baseline, pinpointing the exact root-cause span and remediation.
4. `export_slo_audit_report` — Tamper-evident SHA-256 hash-chained `OBS-*` audit receipts with idempotent `run_key` replay protection.

## Quick Start
```bash
# 1. Failure-first demo: blind uninstrumented agent
python3 naive_blind_agent.py

# 2. End-to-end 4-tool TraceLens MCP pipeline
python3 run_tracelens_pipeline.py

# 3. Launch live FastAPI TraceLens Observability Workbench (port 8056)
python3 tracelens_workbench.py

# 4. Run 12 deterministic pytest tests
pytest -v test_tracelens.py
```
