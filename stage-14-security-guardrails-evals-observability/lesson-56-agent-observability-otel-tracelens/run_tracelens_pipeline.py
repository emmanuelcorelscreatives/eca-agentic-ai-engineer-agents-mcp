#!/usr/bin/env python3
"""End-to-End TraceLens MCP 4-Tool Observability Pipeline Demo."""
from __future__ import annotations

import json
from tracelens_agent import (
    analyze_cost_and_latency,
    export_slo_audit_report,
    get_healthy_baseline_spans,
    get_incident_runaway_spans,
    ingest_otel_span_tree,
    replay_incident_trace,
    reset_state,
)


def main() -> None:
    reset_state()
    print("=== 1. Ingest OpenTelemetry Span Trees (Baseline + 3 AM Incident) ===")
    base_in = ingest_otel_span_tree(
        trace_id="tr-baseline-healthy-001",
        service_name="support-triage-agent",
        spans=get_healthy_baseline_spans(),
    )
    inc_in = ingest_otel_span_tree(
        trace_id="tr-incident-3am-412",
        service_name="support-triage-agent",
        spans=get_incident_runaway_spans(),
    )
    print("Baseline:", json.dumps(base_in))
    print("Incident:", json.dumps(inc_in))

    print("\n=== 2. Analyze Cost, Latency (P50/P95/P99) & Anomalies ===")
    base_an = analyze_cost_and_latency("tr-baseline-healthy-001")
    inc_an = analyze_cost_and_latency("tr-incident-3am-412")
    print(f"Baseline SLO={base_an['slo_status']} tokens={base_an['total_tokens']} cost=${base_an['total_cost_usd']:.4f} p99={base_an['p99_latency_ms']}ms anomalies={base_an['anomaly_count']}")
    print(f"Incident SLO={inc_an['slo_status']} tokens={inc_an['total_tokens']} cost=${inc_an['total_cost_usd']:.4f} projected=${inc_an['projected_batch_cost_usd']:.2f} p99={inc_an['p99_latency_ms']}ms anomalies={inc_an['anomaly_count']}")
    for a in inc_an["anomalies"]:
        print(f"  [{a['severity']}] {a['type']}: {a['detail']}")

    print("\n=== 3. Deterministic Incident Replay vs Healthy Baseline ===")
    rep = replay_incident_trace("tr-incident-3am-412", "tr-baseline-healthy-001")
    print(f"Root Cause Span : {rep['root_cause_span']}")
    print(f"Span Delta      : +{rep['span_delta']} spans ({rep['replay_steps']} total)")
    print(f"Token Explosion : +{rep['token_delta']} tokens ({rep['token_multiplier']}x baseline)")
    print(f"Cost Explosion  : +${rep['cost_delta_usd']:.4f}/trace ({rep['cost_multiplier']}x baseline)")
    print(f"P99 Latency     : +{rep['p99_latency_delta_ms']}ms ({rep['latency_multiplier']}x baseline)")
    print(f"Remediation     : {rep['remediation']}")

    print("\n=== 4. Export SHA-256 Hash-Chained SLO Audit Receipt (Idempotent) ===")
    rec1 = export_slo_audit_report("tr-incident-3am-412", run_key="inc-2026-12-23-0314")
    rec2 = export_slo_audit_report("tr-incident-3am-412", run_key="inc-2026-12-23-0314")
    print(f"Receipt ID : {rec1['receipt_id']} | SLO={rec1['slo_status']} | PII Redacted={rec1['pii_redacted_fields']}")
    print(f"Chain Hash : {rec1['chain_hash'][:24]}... (idempotent_replay={rec2['idempotent_replay']})")


if __name__ == "__main__":
    main()
