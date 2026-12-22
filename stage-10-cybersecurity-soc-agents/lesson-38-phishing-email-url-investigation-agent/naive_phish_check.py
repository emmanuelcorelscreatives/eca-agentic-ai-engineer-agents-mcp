#!/usr/bin/env python3
"""Failure-First Demo: Naive Keyword + SPF-Only Phishing Filter.
Demonstrates why shallow email rules cause BOTH a false positive and a catastrophic false negative.
"""

import json
from pathlib import Path

INBOX = Path(__file__).resolve().parent / "phish_env" / "inbox" / "batch_mail_308.json"


def run_naive_filter() -> None:
    batch = json.loads(INBOX.read_text(encoding="utf-8"))
    print(f"=== NAIVE KEYWORD + SPF-ONLY FILTER ({batch['batch_id']}) ===")
    print("Rule 1: Quarantine if subject contains 'URGENT' or 'INVOICE'")
    print("Rule 2: Otherwise ALLOW if SPF == 'pass'\n")

    for eml in batch["emails"]:
        subj = eml["subject"]
        spf = eml["headers"]["spf"]
        if "urgent" in subj.lower() or "invoice" in subj.lower():
            action = "QUARANTINED"
            note = "<-- FALSE POSITIVE! Legitimate AcmeCloud invoice blocked (SPF/DKIM/DMARC all PASS)"
        elif spf == "pass":
            action = "DELIVERED_TO_INBOX"
            if eml["email_id"] == "EML-308-B":
                note = "<-- FALSE NEGATIVE! $240,000 BEC phish + .pdf.xlsm macro bypassed SPF-only check!"
            else:
                note = "<-- UNINSPECTED! 2-hop redirector URL & DMARC p=none skipped!"
        else:
            action = "QUARANTINED"
            note = ""

        print(f"[{eml['email_id']}] {action:18s} | SPF={spf:4s} | {subj}")
        print(f"            {note}")


if __name__ == "__main__":
    run_naive_filter()
