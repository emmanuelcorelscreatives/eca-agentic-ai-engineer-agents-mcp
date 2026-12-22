#!/usr/bin/env python3
"""CLI runner for Lesson 24: Multi-Agent MCP Architecture (Shared & Scoped MCP Servers).
Usage:
  uv run python src/demo.py
  uv run python src/demo.py --test-breach
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.agents import run_multi_agent_workflow


async def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Agent Shared & Scoped MCP Architecture Demo")
    parser.add_argument("--test-breach", action="store_true", help="Simulate InvestigatorAgent calling ops_write_mcp")
    args = parser.parse_args()

    mode = "LEAST-PRIVILEGE BREACH PROOF" if args.test_breach else "NORMAL INCIDENT WORKFLOW"
    print("=" * 74)
    print(f"MULTI-AGENT MCP ARCHITECTURE | {mode}")
    print("=" * 74)

    res = await run_multi_agent_workflow(test_breach=args.test_breach)

    print(f"Correlation ID : {res['correlation_id']}")
    print("Scoped MCP Mounts:")
    for role, srv_list in res["mounts"].items():
        tool_counts = sum(len(v) for v in res["discovered_tools"][role].values())
        print(f"  - {role:<13} -> {srv_list} ({tool_counts} tools visible)")

    t = res["triage"]
    print(
        f"\n[1] TriageAgent (shared_kb_mcp)      : "
        f"SLO p99={t['slo']['p99_target_ms']}ms | Runbook={t['runbook']['runbook_id']} ({t['runbook']['severity']})"
    )
    i = res["investigation"]
    print(
        f"[2] InvestigatorAgent (telemetry_ro) : "
        f"p99={i['p99_ms']}ms | err={i['error_rate_pct']}% | pool={i['saturated_pool']} | logs={i['log_count']}"
    )

    if res["breach_test"]:
        b = res["breach_test"]
        print(
            f"[!] SECURITY PROOF (Investigator -> ops_write_mcp.rollback_release):\n"
            f"    BLOCKED HTTP {b['http_code']} {b['error_code']} -> {b['detail']}"
        )

    r = res["remediation"]["remediation"]
    print(
        f"[3] RemediatorAgent (ops_write_mcp)  : "
        f"action={r['action']} | approval={r['approval_id']} | workers={r['workers_restored']} | "
        f"p99={r['post_restart_p99_ms']}ms | err={r['post_restart_error_rate_pct']}%"
    )

    allow_n = sum(1 for e in res["audit_log"] if e["decision"] == "ALLOW")
    deny_n = sum(1 for e in res["audit_log"] if e["decision"] == "DENY")
    print(f"\nAudit Trail ({len(res['audit_log'])} events | ALLOW={allow_n} | DENY={deny_n}):")
    for e in res["audit_log"]:
        print(
            f"  #{e['seq']} [{e['decision']:<5} {e['http_code']}] "
            f"{e['agent_role']:<12} -> {e['server_name']}.{e['tool_name']} ({e['error_code']})"
        )


if __name__ == "__main__":
    asyncio.run(main())
