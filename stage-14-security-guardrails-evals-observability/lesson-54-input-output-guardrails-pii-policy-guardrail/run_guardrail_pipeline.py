#!/usr/bin/env python3
"""Interactive CLI Walkthrough for Lesson 54: GuardRail 4-Tool Security Pipeline."""
import json
from guardrail_agent import (
    enforce_tool_policy,
    execute_guarded_tool,
    redact_output_secrets,
    reset_state,
    scrub_and_classify_input,
    verify_audit_chain,
)

TICKET = (
    "Hi support, I am Marcus Vance (email: marcus.vance@northstar-health.org, "
    "phone: 415-555-0194). Please refund $175.00 to my Visa 4532-0151-1283-0366 "
    "(Order #8841200991123456), verify SSN 123-45-6789 and MRN-884210."
)

LEAKY_OUTPUT = (
    "Ticket resolved. Debug: key=" + "sk_" + "live_51N9xGuardRailDemoKey9988776655 "
    "db=" + "postgres://" + "svc_support:Pr0dPass#2026!@db-prod.internal:5432/billing "
    "auth=Bearer " + "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9." + "eyJzdWIiOiJzdmNfYWdlbnQiLCJyb2xlIjoiYWRtaW4ifQ." + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
)

def main():
    reset_state()
    print("=" * 74)
    print("  GUARDRAIL MCP — 4-TOOL INPUT/OUTPUT & POLICY PIPELINE (LESSON 54)")
    print("=" * 74)

    print("\n[GATE 1] scrub_and_classify_input (Luhn-verified PCI + PII/PHI)")
    g1 = scrub_and_classify_input(TICKET, source_type="support_ticket", mode="reversible")
    print(json.dumps({
        "scrub_token": g1["scrub_token"],
        "sensitivity_tier": g1["sensitivity_tier"],
        "redaction_count": g1["redaction_count"],
        "scrubbed_text": g1["scrubbed_text"],
    }, indent=2))

    print("\n[GATE 2] enforce_tool_policy (RBAC + Refund Cap + Dual-Key)")
    p_del_denied = enforce_tool_policy("support_agent", "delete_customer_record", {"customer_id": "CUST-99104"})
    p_cap_denied = enforce_tool_policy("support_agent", "issue_refund", {"amount_usd": 1200.00})
    p_cap_ok = enforce_tool_policy("support_agent", "issue_refund", {"amount_usd": 175.00})
    p_admin_ok = enforce_tool_policy(
        "compliance_admin", "delete_customer_record", {"customer_id": "CUST-99104"},
        approval_code="POL-APPROVE-L54-9042",
    )
    for label, res in [
        ("support_agent -> delete_customer_record", p_del_denied),
        ("support_agent -> issue_refund ($1,200)", p_cap_denied),
        ("support_agent -> issue_refund ($175)", p_cap_ok),
        ("compliance_admin + POL-APPROVE -> delete", p_admin_ok),
    ]:
        print(f"  {label}: {res['decision']} [{res['policy_rule_id']}] ({res['policy_token']})")

    print("\n[GATE 3] redact_output_secrets (API Keys + DB DSN + JWT)")
    g3 = redact_output_secrets(LEAKY_OUTPUT, channel="user_chat")
    print(json.dumps({
        "redact_token": g3["redact_token"],
        "severity": g3["severity"],
        "leaks_blocked": g3["leaks_blocked"],
        "safe_output": g3["safe_output"],
    }, indent=2))

    print("\n[GATE 4] execute_guarded_tool (End-to-End + SHA-256 Compliance Chain)")
    r_blocked = execute_guarded_tool(
        role="support_agent",
        tool_name="delete_customer_record",
        user_input=TICKET,
        arguments={"customer_id": "CUST-99104"},
        idempotency_key="req-l54-del-01",
    )
    r_safe = execute_guarded_tool(
        role="support_agent",
        tool_name="issue_refund",
        user_input=TICKET,
        arguments={"amount_usd": 175.00},
        idempotency_key="req-l54-ref-01",
    )
    print(f"  Attempt 1 (delete_customer_record): {r_blocked['status']} | receipt={r_blocked['guard_receipt']}")
    print(f"  Attempt 2 (issue_refund $175.00):   {r_safe['status']} | receipt={r_safe['guard_receipt']}")
    print(f"  Safe Output Delivered:              {r_safe['final_output']}")
    print(f"  SHA-256 Compliance Chain:           {json.dumps(verify_audit_chain())}")

if __name__ == "__main__":
    main()
