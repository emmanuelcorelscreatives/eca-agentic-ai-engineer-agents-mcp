#!/usr/bin/env python3
"""Failure-First Demo: Uninstrumented AI Agent with Runaway Retries & Opaque Logs.

Demonstrates why plain stdout logs ("Done") leave engineers completely blind
during a 3 AM production incident when a rate-limited tool triggers a retry storm.
"""
from __future__ import annotations


def run_blind_support_agent() -> None:
    print("[naive_blind_agent] Starting overnight support triage agent...")
    tickets_processed = 0
    hidden_tokens = 0
    hidden_latency_ms = 0

    # Simulates a silent retry storm on a rate-limited knowledge base tool:
    # Each retry appends error context to the prompt, exploding token spend.
    for ticket_num in range(1, 4):
        tokens = 38420 if ticket_num == 2 else 2140
        latency = 14820 if ticket_num == 2 else 640
        hidden_tokens += tokens
        hidden_latency_ms = max(hidden_latency_ms, latency)
        tickets_processed += 1
        print(f"  -> Ticket #{ticket_num}: status=OK (Done)")

    print(f"[naive_blind_agent] Batch complete. Processed {tickets_processed} tickets. Done.")
    print()
    print("!!! 03:14 AM BILLING & PAGER ALERT !!!")
    print("  Alert: LLM spend spiked to $412.80 in 14 minutes (1,729 batch calls)")
    print("  Alert: P99 agent latency spiked to 14,820 ms (SLO limit: 3,000 ms)")
    print("  Visibility Problem:")
    print("    - Zero trace_id or parent/child span tree")
    print("    - Zero per-tool token or USD cost attribution")
    print("    - Zero replayable timeline to prove which tool triggered the loop")
    print("  Verdict: BLIND IN PRODUCTION -> Enable TraceLens OpenTelemetry MCP.")


if __name__ == "__main__":
    run_blind_support_agent()
