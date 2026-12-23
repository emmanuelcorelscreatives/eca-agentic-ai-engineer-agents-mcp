#!/usr/bin/env python3
"""OpsMesh End-to-End CLI Pipeline Demo (Stage 15, Lesson 59)."""
from __future__ import annotations

from opsmesh_core import OpsMeshPlatform


def main() -> None:
    platform = OpsMeshPlatform()
    print("=" * 76)
    print("  OPSMESH MULTI-AGENT ENTERPRISE PLATFORM — INC-2026-491")
    print("=" * 76)

    state = platform.run_until_approval_gate()
    print(f"[1/4 TriageAgent]      trace_id={state.triage.trace_id}")
    print(f"     Deduplicated {state.triage.raw_alert_count} alerts -> {state.triage.deduplicated_root_incidents} root P1 incident")
    print(f"     Affected services: {', '.join(state.triage.affected_services)}")
    print()

    print(f"[2/4 DiagnosticsAgent] server=mcp-telemetry (read-only)")
    print(f"     {state.diagnostics.diagnosis_summary}")
    print()

    # Demonstrate hard least-privilege isolation live
    try:
        platform.router.invoke(
            "DiagnosticsAgent", "mcp-remediation", "execute_approved_remediation",
            trace_id=state.triage.trace_id, incident_id="INC-2026-491",
            action="restart_primary_db", approver="none", approval_token=None, diff_sha256="none",
        )
    except PermissionError as exc:
        print(f"[SECURITY GUARD]       {exc}")
    print()

    print(f"[3/4 RunbookAgent]     server=mcp-runbooks (read-only)")
    print(f"     Matched {state.runbook.runbook_id}: {state.runbook.recommended_action}")
    print(f"     Blast radius: {state.runbook.blast_radius['risk_tier']} "
          f"(downtime ~{state.runbook.blast_radius['estimated_downtime_sec']}s, reversible=True)")
    print()

    print(f"[4/4 SupervisorGate]   server=mcp-remediation (policy-gated write)")
    print(f"     Dry-run diff SHA-256 : {state.diff_preview['diff_sha256'][:24]}...")
    resolved = platform.resolve_supervisor_decision(decision="APPROVE", approver="sre-oncall-lead")
    assert resolved.outcome is not None
    print(f"     Decision             : {resolved.outcome.decision} by {resolved.outcome.approver}")
    print(f"     Audit Receipt SHA-256: {resolved.outcome.audit_receipt_sha256[:24]}...")
    print(f"     Post-check           : primary={resolved.outcome.post_check['active_primary']}, "
          f"error_rate={resolved.outcome.post_check['error_rate_pct']}%, "
          f"p99={resolved.outcome.post_check['p99_latency_ms']}ms")
    print()
    print(f"[EFFICIENCY] Prompt tokens: {resolved.prompt_tokens:,} (vs 225,270 monolith = 97.8% reduction)")
    print(f"             Incident cost: ${resolved.estimated_cost_usd:.2f} USD (vs $3.38 USD monolith)")
    print("=" * 76)


if __name__ == "__main__":
    main()
