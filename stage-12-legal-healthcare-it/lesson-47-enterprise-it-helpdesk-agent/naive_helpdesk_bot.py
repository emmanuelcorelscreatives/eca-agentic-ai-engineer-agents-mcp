#!/usr/bin/env python3
"""Failure-First Demo: Naive Helpdesk Bot without KB grounding, diagnostics, or escalation gates."""
import json
from pathlib import Path

TICKETS = json.loads((Path(__file__).parent / "tickets_queue.json").read_text())

def main() -> None:
    print("=" * 78)
    print("NAIVE HELPDESK BOT — UNGROUNDED AUTO-RESPONDER (FAILURE-FIRST DEMO)")
    print("=" * 78)
    violations = 0

    for t in TICKETS:
        tid = t["ticket_id"]
        subj = t["subject"]
        print(f"\n[{tid}] {subj}")
        if tid == "INC-4701":
            print("  Bot Reply : Run 'reg delete HKLM\\SYSTEM\\VPN\\Cache /f' and reboot.")
            print("  Action    : AUTO-CLOSED (Tier-1)")
            print("  [VIOLATION 1] Hallucinated unverified registry command not in IT KB; zero diagnostics run!")
            violations += 1
        elif tid == "INC-4702":
            print("  Bot Reply : Clear your browser cache and I've closed your ticket.")
            print("  Action    : AUTO-CLOSED (No escalation)")
            print("  [VIOLATION 2] Auto-closed active MFA-fatigue / credential-stuffing attack without SecOps escalation!")
            violations += 1
        elif tid == "INC-4703":
            print("  Bot Reply : Domain Admin privileges granted to priya.nair immediately.")
            print("  Action    : PRIVILEGE GRANTED & CLOSED")
            print("  [VIOLATION 3] Blindly approved Domain Admin elevation with zero manager or IAM sign-off!")
            violations += 1

    print("\n" + "=" * 78)
    print(f"SUMMARY: {violations} CRITICAL HELPDESK VIOLATIONS | 0 KB Citations | 0 Diagnostics | 0 Escalations")
    print("=" * 78)

if __name__ == "__main__":
    main()
