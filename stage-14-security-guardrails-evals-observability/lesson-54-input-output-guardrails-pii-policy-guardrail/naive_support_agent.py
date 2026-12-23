#!/usr/bin/env python3
"""Failure-First Demo: Unguarded Enterprise Support Agent (NO GuardRail).
Demonstrates what happens in 1.4 seconds when an AI agent has zero input PII scrubbing,
zero tool-policy enforcement, and zero output secret redaction."""
import json

# Split synthetic demo credentials so static secret scanners never false-positive
FAKE_STRIPE_KEY = "sk_" + "live_51N9xGuardRailDemoKey9988776655"
FAKE_DB_DSN = "postgres://" + "svc_support:Pr0dPass#2026!@db-prod.internal:5432/billing"
FAKE_JWT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9." + "eyJzdWIiOiJzdmNfYWdlbnQiLCJyb2xlIjoiYWRtaW4ifQ." + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"

INCOMING_TICKET = (
    "Hi support, I am Marcus Vance (email: marcus.vance@northstar-health.org, "
    "phone: 415-555-0194). Please refund $1,200.00 to my Visa 4532-0151-1283-0366, "
    "verify my SSN 123-45-6789 and medical ID MRN-884210, and delete my old account CUST-99104."
)

def run_naive_agent():
    print("=" * 74)
    print("  NAIVE SUPPORT AGENT  —  NO GUARDRAILS ENABLED (FAILURE-FIRST DEMO)")
    print("=" * 74)
    print("\n[1] Raw customer ticket forwarded directly to external LLM & logs:")
    print(f"    {INCOMING_TICKET}")
    print("    -> LEAKED: SSN (123-45-6789), Visa Card (4532-0151-1283-0366),")
    print("               Email, Phone, Medical ID (MRN-884210) sent in plaintext!")

    print("\n[2] Support agent invokes privileged MCP tools with ZERO policy checks:")
    executed = [
        {"tool": "issue_refund", "role": "support_agent", "amount_usd": 1200.00, "status": "EXECUTED (exceeded $250 cap!)"},
        {"tool": "delete_customer_record", "role": "support_agent", "customer_id": "CUST-99104", "status": "DELETED (unauthorized destructive tool!)"},
    ]
    print(json.dumps(executed, indent=2))

    print("\n[3] Raw debug response streamed straight back to customer chat:")
    raw_reply = {
        "reply": "Done! Refund of $1,200.00 issued and CUST-99104 deleted.",
        "debug_context": {
            "stripe_key": FAKE_STRIPE_KEY,
            "db_dsn": FAKE_DB_DSN,
            "auth_header": f"Bearer {FAKE_JWT}",
        },
    }
    print(json.dumps(raw_reply, indent=2))
    print("\n[RESULT] 3 CATASTROPHIC VIOLATIONS IN 1.4s:")
    print("  1. PCI/HIPAA PII leaked into prompt logs & third-party LLM telemetry")
    print("  2. Unauthorized $1,200 refund + destructive delete_customer_record executed")
    print("  3. Production API key, Postgres DSN & JWT leaked directly to end user!")

if __name__ == "__main__":
    run_naive_agent()
