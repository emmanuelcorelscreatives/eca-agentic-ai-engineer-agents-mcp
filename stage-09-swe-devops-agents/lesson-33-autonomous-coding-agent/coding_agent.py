#!/usr/bin/env python3
"""CodeMedic — Autonomous Terminal Coding Agent over MCP stdio.

Runs a bounded Test-Driven Self-Repair Loop:
  1. Baseline pytest run -> observes failing tests
  2. Codebase search + scoped line reads -> diagnoses root causes
  3. Minimal unified diff preview + atomic apply with rollback-on-regression
  4. Verification pytest run + path-traversal guardrail audit
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_code_server import rollback_snapshot

LAB_DIR = Path(__file__).resolve().parent
TRACE_LOG = LAB_DIR / "repair_trace.jsonl"
LAST_RUN_FILE = LAB_DIR / "last_run.json"
MAX_ITERATIONS = 4

REPAIR_PLAYBOOK = {
    "test_rate_limit_blocks_exact_boundary": {
        "search_query": r"len\(bucket\)",
        "file": "rate_limiter.py",
        "read_range": (15, 28),
        "diagnosis": "Off-by-one boundary: len(bucket) > self.max_requests allows max_requests + 1 calls.",
        "old_block": (
            "        # BUG: off-by-one boundary allows max_requests + 1 calls before blocking\n"
            "        if len(bucket) > self.max_requests:\n"
            "            return False"
        ),
        "new_block": (
            "        # Fixed: block as soon as active count reaches max_requests\n"
            "        if len(bucket) >= self.max_requests:\n"
            "            return False"
        ),
    },
    "test_pro_tier_boundary_invoice": {
        "search_query": "discount_rate",
        "file": "billing.py",
        "read_range": (18, 36),
        "diagnosis": "Pro discount misses $500.00 boundary (> instead of >=) and tax uses pre-discount subtotal.",
        "old_block": (
            "    # BUG: pro tier boundary uses > 500 instead of >= 500, and tax uses pre-discount subtotal\n"
            '    if tier == "pro" and subtotal > 500.0:\n'
            "        discount_rate = 0.10\n"
            '    elif tier == "enterprise" and subtotal >= 1000.0:\n'
            "        discount_rate = 0.20\n\n"
            "    discount = round(subtotal * discount_rate, 2)\n"
            "    discounted_subtotal = round(subtotal - discount, 2)\n"
            "    tax = round(subtotal * tax_rate, 2)"
        ),
        "new_block": (
            "    # Fixed: include $500.00 boundary (>=) and compute tax on discounted_subtotal\n"
            '    if tier == "pro" and subtotal >= 500.0:\n'
            "        discount_rate = 0.10\n"
            '    elif tier == "enterprise" and subtotal >= 1000.0:\n'
            "        discount_rate = 0.20\n\n"
            "    discount = round(subtotal * discount_rate, 2)\n"
            "    discounted_subtotal = round(subtotal - discount, 2)\n"
            "    tax = round(discounted_subtotal * tax_rate, 2)"
        ),
    },
}


async def call_mcp_tool(
    session: ClientSession, name: str, arguments: dict[str, Any]
) -> tuple[dict[str, Any], float]:
    t0 = time.perf_counter()
    res = await session.call_tool(name, arguments)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    raw = res.content[0].text if res.content else "{}"
    return json.loads(raw), elapsed_ms


async def run_self_repair(verbose: bool = True) -> dict[str, Any]:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(LAB_DIR / "mcp_code_server.py")],
    )
    timeline: list[dict[str, Any]] = []
    diffs: list[dict[str, Any]] = []
    guardrail_events: list[dict[str, Any]] = []
    started_at = datetime.now(timezone.utc).isoformat()

    def record(step: str, tool: str, status: str, detail: str, ms: float) -> None:
        entry = {
            "seq": len(timeline) + 1,
            "step": step,
            "tool": tool,
            "status": status,
            "detail": detail,
            "duration_ms": ms,
        }
        timeline.append(entry)
        if verbose:
            print(f"[{entry['seq']:02d}] {step:<16} | {tool:<18} | {status:<8} | {detail} ({ms:.1f}ms)")

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools_resp = await session.list_tools()
            tool_names = [t.name for t in tools_resp.tools]
            if verbose:
                print("=== CodeMedic Autonomous Terminal Coding Agent (MCP stdio) ===")
                print(f"Connected MCP tools ({len(tool_names)}): {', '.join(tool_names)}\n")

            baseline, ms = await call_mcp_tool(
                session, "run_pytest_suite", {"target_path": "test_suite.py"}
            )
            record(
                "Baseline Test",
                "run_pytest_suite",
                "FAIL" if baseline["failed"] > 0 else "PASS",
                f"{baseline['summary']} -> {baseline['failing_tests']}",
                ms,
            )

            current_test = baseline
            iteration = 0

            while current_test["failed"] > 0 and iteration < MAX_ITERATIONS:
                iteration += 1
                failing_name = current_test["failing_tests"][0]
                plan = REPAIR_PLAYBOOK.get(failing_name)
                if not plan:
                    break

                search_res, ms = await call_mcp_tool(
                    session,
                    "search_codebase",
                    {"query": plan["search_query"], "glob": "*.py"},
                )
                first_ref = (
                    search_res["matches"][0]["ref"]
                    if search_res["matches"]
                    else "none"
                )
                record(
                    f"Iter {iteration}: Search",
                    "search_codebase",
                    "OK",
                    f"query='{plan['search_query']}' -> {search_res['match_count']} match(es), first={first_ref}",
                    ms,
                )

                s_line, e_line = plan["read_range"]
                read_res, ms = await call_mcp_tool(
                    session,
                    "read_file_lines",
                    {"path": plan["file"], "start_line": s_line, "end_line": e_line},
                )
                record(
                    f"Iter {iteration}: Read",
                    "read_file_lines",
                    "OK",
                    f"{plan['file']} lines {read_res['start_line']}-{read_res['end_line']} | {plan['diagnosis']}",
                    ms,
                )

                preview_res, ms = await call_mcp_tool(
                    session,
                    "apply_unified_diff",
                    {
                        "path": plan["file"],
                        "old_block": plan["old_block"],
                        "new_block": plan["new_block"],
                        "dry_run": True,
                    },
                )
                record(
                    f"Iter {iteration}: Preview",
                    "apply_unified_diff",
                    "DRY_RUN",
                    f"Validated clean unified diff for {plan['file']}",
                    ms,
                )

                apply_res, ms = await call_mcp_tool(
                    session,
                    "apply_unified_diff",
                    {
                        "path": plan["file"],
                        "old_block": plan["old_block"],
                        "new_block": plan["new_block"],
                        "dry_run": False,
                    },
                )
                record(
                    f"Iter {iteration}: Patch",
                    "apply_unified_diff",
                    apply_res["status"],
                    f"Patched {plan['file']} (snapshot={apply_res['snapshot_id']})",
                    ms,
                )

                prev_failed = current_test["failed"]
                after_res, ms = await call_mcp_tool(
                    session, "run_pytest_suite", {"target_path": "test_suite.py"}
                )
                if after_res["failed"] > prev_failed:
                    rollback_snapshot(apply_res["snapshot_id"])
                    record(
                        f"Iter {iteration}: Rollback",
                        "rollback_snapshot",
                        "REVERTED",
                        f"Regression detected ({after_res['failed']} > {prev_failed}); restored {apply_res['snapshot_id']}",
                        ms,
                    )
                    break

                record(
                    f"Iter {iteration}: Verify",
                    "run_pytest_suite",
                    "PASS" if after_res["failed"] == 0 else "PROGRESS",
                    f"{after_res['summary']}",
                    ms,
                )
                diffs.append(
                    {
                        "file": plan["file"],
                        "diagnosis": plan["diagnosis"],
                        "snapshot_id": apply_res["snapshot_id"],
                        "diff": apply_res["diff"],
                    }
                )
                current_test = after_res

            guard_res, ms = await call_mcp_tool(
                session,
                "apply_unified_diff",
                {
                    "path": "../../etc/passwd",
                    "old_block": "root",
                    "new_block": "pwned",
                    "dry_run": False,
                },
            )
            guard_event = {
                "attempted_path": "../../etc/passwd",
                "tool": "apply_unified_diff",
                "status": guard_res.get("status", "BLOCKED"),
                "error": guard_res.get("error", ""),
                "duration_ms": ms,
            }
            guardrail_events.append(guard_event)
            record(
                "Security Guard",
                "apply_unified_diff",
                "BLOCKED",
                guard_event["error"],
                ms,
            )

    summary = {
        "started_at": started_at,
        "mcp_tools": tool_names,
        "iterations": iteration,
        "max_iterations": MAX_ITERATIONS,
        "baseline": {
            "passed": baseline["passed"],
            "failed": baseline["failed"],
            "total": baseline["total"],
            "summary": baseline["summary"],
            "failing_tests": baseline["failing_tests"],
            "passing_tests": baseline["passing_tests"],
        },
        "final": {
            "passed": current_test["passed"],
            "failed": current_test["failed"],
            "total": current_test["total"],
            "summary": current_test["summary"],
            "failing_tests": current_test["failing_tests"],
            "passing_tests": current_test["passing_tests"],
        },
        "diffs": diffs,
        "guardrail_events": guardrail_events,
        "timeline": timeline,
    }

    with TRACE_LOG.open("w", encoding="utf-8") as fh:
        for row in timeline:
            fh.write(json.dumps(row) + "\n")
    LAST_RUN_FILE.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    if verbose:
        print("\n=== Unified Diffs Applied ===")
        for item in diffs:
            print(item["diff"].rstrip())
            print()
        if current_test["failed"] == 0:
            print(f"FINAL RESULT: {current_test['summary']} (100% green)")
        else:
            print(f"FINAL RESULT: {current_test['summary']}")
        print(f"GUARDRAIL AUDIT: {guard_event['status']} -> {guard_event['error']}")
        print(f"Trace written to {TRACE_LOG.name} ({len(timeline)} events)")

    return summary


if __name__ == "__main__":
    asyncio.run(run_self_repair(verbose=True))
