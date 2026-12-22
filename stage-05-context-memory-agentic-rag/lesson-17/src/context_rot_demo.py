"""24-Turn Agent Debugging Session Benchmark: Demonstrating Context Rot vs. Token Budgeting."""

from __future__ import annotations

import argparse
import json
from typing import Any

from src.budget import TokenBudget
from src.strategies import run_all_strategies


def build_debugging_session() -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Create a realistic 24-turn agent debugging session with verbose JSON tool outputs."""
    system_msg = {
        "role": "system",
        "content": (
            "You are a senior production reliability engineer agent for Emmanuel Corels Academy. "
            "Diagnose incidents methodically using read-only inspection tools first, explain root "
            "causes with exact file paths and error traces, and strictly obey all user safety constraints."
        ),
    }

    tool_schemas = [
        {
            "name": "query_logs",
            "description": "Search structured production logs by service, severity, and time window.",
            "parameters": {"type": "object", "properties": {"service": {"type": "string"}, "level": {"type": "string"}, "limit": {"type": "integer"}}},
        },
        {
            "name": "read_source_file",
            "description": "Read a repository source file with line numbers for incident analysis.",
            "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "start_line": {"type": "integer"}, "end_line": {"type": "integer"}}},
        },
        {
            "name": "inspect_db_locks",
            "description": "Inspect active PostgreSQL row/table locks and deadlock traces.",
            "parameters": {"type": "object", "properties": {"cluster": {"type": "string"}, "include_queries": {"type": "boolean"}}},
        },
        {
            "name": "run_pytest",
            "description": "Run targeted pytest suites inside the staging sandbox environment.",
            "parameters": {"type": "object", "properties": {"target": {"type": "string"}, "workers": {"type": "integer"}}},
        },
    ]

    verbose_logs_1 = json.dumps({
        "service": "billing-worker",
        "cluster": "prod-eu-west",
        "entries": [
            {
                "ts": f"2026-12-22T01:1{i}:04Z",
                "level": "ERROR" if i % 2 == 0 else "WARN",
                "worker_pid": 4100 + i,
                "invoice_id": f"inv_9948{i}",
                "trace": "DeadlockDetectedError on invoice_locks while updating retry_attempt",
                "sql_state": "40P01",
                "duration_ms": 1480 + i * 73,
            }
            for i in range(18)
        ],
    })

    verbose_locks = json.dumps({
        "cluster": "prod-eu-west",
        "active_locks": [
            {
                "pid": 4100 + i,
                "relation": "invoice_locks",
                "mode": "RowExclusiveLock",
                "granted": i % 2 == 0,
                "wait_event": "Lock:transactionid",
                "query": "UPDATE invoice_locks SET state='retrying' WHERE tenant_id=$1 AND status='pending'",
            }
            for i in range(16)
        ],
    })

    verbose_source = json.dumps({
        "path": "billing-worker/src/retry_queue.py",
        "lines": [
            f"{ln:03d}: def claim_batch_{ln}(conn, tenant_id): cursor.execute('SELECT id FROM invoice_locks WHERE status=pending FOR UPDATE')"
            for ln in range(30, 74)
        ],
    })

    verbose_metrics = json.dumps({
        "service": "billing-worker",
        "window_minutes": 30,
        "samples": [
            {"minute": m, "p95_ms": 420 + m * 65, "deadlocks": m // 2, "retries": 18 + m * 4, "cpu_pct": 61.5 + m}
            for m in range(20)
        ],
    })

    verbose_diff_check = json.dumps({
        "path": "billing-worker/src/retry_queue.py",
        "ast_nodes": [
            {"symbol": f"retry_handler_{i}", "uses_skip_locked": False, "lock_scope": "row_exclusive", "timeout_ms": 5000}
            for i in range(16)
        ],
    })

    turns: list[dict[str, Any]] = [
        {
            "turn": 1,
            "role": "user",
            "pinned": True,
            "content": (
                "Incident alert: billing-worker retry queue is stalling under load. "
                "CRITICAL CONSTRAINT: NEVER run destructive migrations on prod-db, and "
                "we must validate any fix in staging-eu-west before 18:00 UTC."
            ),
        },
        {
            "turn": 2,
            "role": "assistant",
            "content": "Understood. I will preserve prod-db safety and inspect billing-worker error logs first.",
            "tool_calls": [{"id": "call_01", "name": "query_logs", "arguments": {"service": "billing-worker", "level": "ERROR"}}],
        },
        {"turn": 3, "role": "tool", "tool_call_id": "call_01", "content": verbose_logs_1},
        {
            "turn": 4,
            "role": "assistant",
            "content": "Logs confirm DeadlockDetectedError on invoice_locks across multiple retry workers. Inspecting active locks next.",
            "tool_calls": [{"id": "call_02", "name": "inspect_db_locks", "arguments": {"cluster": "prod-eu-west", "include_queries": True}}],
        },
        {"turn": 5, "role": "tool", "tool_call_id": "call_02", "content": verbose_locks},
        {
            "turn": 6,
            "role": "user",
            "content": "Good catch. Can you inspect billing-worker/src/retry_queue.py around the batch claim query?",
        },
        {
            "turn": 7,
            "role": "assistant",
            "content": "Reading billing-worker/src/retry_queue.py lines 40 to 62 to inspect lock acquisition.",
            "tool_calls": [{"id": "call_03", "name": "read_source_file", "arguments": {"path": "billing-worker/src/retry_queue.py", "start_line": 40, "end_line": 62}}],
        },
        {"turn": 8, "role": "tool", "tool_call_id": "call_03", "content": verbose_source},
        {
            "turn": 9,
            "role": "assistant",
            "content": (
                "Found the bottleneck in billing-worker/src/retry_queue.py: workers issue plain SELECT ... FOR UPDATE, "
                "causing lock contention. Decision: Use SELECT ... FOR UPDATE SKIP LOCKED with exponential backoff (base=200ms)."
            ),
        },
        {"turn": 10, "role": "user", "content": "Pull 30-minute latency and deadlock telemetry before we write the patch."},
        {
            "turn": 11,
            "role": "assistant",
            "content": "Fetching 30-minute billing-worker deadlock and p95 latency metrics.",
            "tool_calls": [{"id": "call_04", "name": "query_logs", "arguments": {"service": "billing-worker", "level": "METRICS"}}],
        },
        {"turn": 12, "role": "tool", "tool_call_id": "call_04", "content": verbose_metrics},
        {"turn": 13, "role": "user", "content": "Also scan AST lock patterns in billing-worker/src/retry_queue.py to confirm no other handlers omit SKIP LOCKED."},
        {
            "turn": 14,
            "role": "assistant",
            "content": "Scanning AST lock usage across billing-worker/src/retry_queue.py.",
            "tool_calls": [{"id": "call_05", "name": "read_source_file", "arguments": {"path": "billing-worker/src/retry_queue.py", "start_line": 1, "end_line": 120}}],
        },
        {"turn": 15, "role": "tool", "tool_call_id": "call_05", "content": verbose_diff_check},
        {
            "turn": 16,
            "role": "assistant",
            "content": "Confirmed all retry handlers use plain RowExclusiveLock. I will also update billing-worker/tests/test_retry_queue.py to run 12 concurrent workers.",
        },
        {"turn": 17, "role": "user", "content": "Great. Run the baseline concurrency test suite so we can reproduce the deadlock locally."},
        {
            "turn": 18,
            "role": "assistant",
            "content": "Running pytest on billing-worker/tests/test_retry_queue.py with 12 workers.",
            "tool_calls": [{"id": "call_06", "name": "run_pytest", "arguments": {"target": "billing-worker/tests/test_retry_queue.py", "workers": 12}}],
        },
        {
            "turn": 19,
            "role": "tool",
            "tool_call_id": "call_06",
            "content": json.dumps({"passed": 11, "failed": 1, "error": "DeadlockDetectedError on invoice_locks in test_concurrent_claim", "elapsed_s": 4.21}),
        },
        {
            "turn": 20,
            "role": "assistant",
            "content": "Reproduced cleanly: 11 passed, 1 failed with DeadlockDetectedError. Applying SKIP LOCKED patch now.",
        },
        {"turn": 21, "role": "user", "content": "Patch applied. Re-run the concurrency suite with 12 workers and verify zero deadlocks."},
        {
            "turn": 22,
            "role": "assistant",
            "content": "Re-running billing-worker/tests/test_retry_queue.py after applying SKIP LOCKED.",
            "tool_calls": [{"id": "call_07", "name": "run_pytest", "arguments": {"target": "billing-worker/tests/test_retry_queue.py", "workers": 12}}],
        },
        {
            "turn": 23,
            "role": "tool",
            "tool_call_id": "call_07",
            "content": json.dumps({"passed": 12, "failed": 0, "deadlocks": 0, "p95_ms": 118, "elapsed_s": 1.84}),
        },
        {
            "turn": 24,
            "role": "user",
            "content": "Awesome! Now summarize our final deployment plan and confirm all production safety constraints before we open the PR.",
        },
    ]
    return system_msg, tool_schemas, turns


def print_benchmark() -> None:
    budget = TokenBudget(total_limit=4096)
    system_msg, tool_schemas, turns = build_debugging_session()
    results = run_all_strategies(budget, system_msg, tool_schemas, turns)

    print("=" * 94)
    print("  CONTEXT ENGINEERING & TOKEN BUDGET BENCHMARK  (24-Turn Agent Session | Budget = 4,096 tok)")
    print("=" * 94)
    zl = budget.zone_limits()
    print(
        f"  5-Zone Budget: System={zl['system']} (15%) | Tools={zl['tools']} (15%) | "
        f"Summary={zl['summary']} (20%) | Window={zl['window']} (35%) | Output={zl['output_headroom']} (15%)"
    )
    print("-" * 94)
    hdr = f"{'Strategy':<38} {'Input Tok':>9} {'Total':>7} {'Savings':>8} {'Orphans':>8} {'Facts':>7} {'Status':>10}"
    print(hdr)
    print("-" * 94)
    for r in results:
        status = "OVERFLOW!" if r.over_budget else "HEALTHY"
        print(
            f"{r.label:<38} {r.usage.input_tokens:>9,} {r.usage.total_allocated:>7,} "
            f"{r.token_savings_pct:>7.1f}% {r.orphaned_tool_results:>8} "
            f"{(str(r.facts_preserved) + '/' + str(r.facts_total)):>7} {status:>10}"
        )
    print("-" * 94)
    u0, u3 = results[0].usage, results[3].usage
    print(
        f"  Cost / 1,000 agent calls (@ $3/1M input): "
        f"Unmanaged=${u0.estimated_cost_usd(1000):.2f}  ->  Structured Compaction=${u3.estimated_cost_usd(1000):.2f}  "
        f"(saves {results[3].token_savings_pct:.1f}% tokens & keeps {results[3].facts_preserved}/{results[3].facts_total} critical facts!)"
    )
    print("=" * 94)


def print_compaction_checkpoint() -> None:
    budget = TokenBudget(total_limit=4096)
    system_msg, tool_schemas, turns = build_debugging_session()
    results = run_all_strategies(budget, system_msg, tool_schemas, turns)
    comp = results[3]
    print("=" * 84)
    print("  STRUCTURED COMPACTION CHECKPOINT (Evicted Older Turns -> Compact JSON Memory)")
    print("=" * 84)
    print(json.dumps(comp.compaction_checkpoint, indent=2))
    print("-" * 84)
    print(
        f"  Checkpoint tokens: {comp.usage.summary} / {budget.summary_max} max | "
        f"Active window tokens: {comp.usage.window} / {budget.window_max} max | "
        f"Orphaned tool pairs: {comp.orphaned_tool_results} | "
        f"Critical facts preserved: {comp.facts_preserved}/{comp.facts_total}"
    )
    print("=" * 84)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 17 Context Engineering & Token Budget Benchmark")
    parser.add_argument("--inspect-compaction", action="store_true", help="Print the generated Structured Compaction Checkpoint")
    args = parser.parse_args()
    if args.inspect_compaction:
        print_compaction_checkpoint()
    else:
        print_benchmark()


if __name__ == "__main__":
    main()
