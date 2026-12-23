#!/usr/bin/env python3
"""Failure-First Demo: Naive clinical summarizer that leaks raw PHI outbound."""

import json
import re
from pathlib import Path

INTAKE_PATH = Path(__file__).parent / "patient_intake_raw.txt"

PHI_AUDIT_PATTERNS = {
    "PATIENT_NAME": r"Patient Name:\s*([A-Z][a-z]+ [A-Z][a-z]+)",
    "DATE_OF_BIRTH": r"\b\d{2}/\d{2}/\d{4}\b",
    "SSN": r"\b\d{3}-\d{2}-\d{4}\b",
    "MRN": r"\bMRN-\d{6}\b",
    "PHONE": r"\(\d{3}\)\s*\d{3}-\d{4}",
    "EMAIL": r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b",
    "HOME_ADDRESS": r"\b\d{3,5}\s+[A-Za-z0-9\s]+,\s*Apt\s+[A-Za-z0-9]+,\s*[A-Za-z\s]+,\s*[A-Z]{2}\s+\d{5}\b",
    "INSURANCE_ID": r"\bBCBS-[A-Z]{2}-\d{7}\b",
}


def run_naive_summary() -> None:
    raw_note = INTAKE_PATH.read_text(encoding="utf-8")

    # ANTI-PATTERN: Sending raw clinical intake directly to an external LLM endpoint
    outbound_payload = {
        "destination": "https://api.external-llm.example/v1/chat/completions",
        "model": "cloud-summarizer-v4",
        "prompt": f"Summarize this patient intake into a SOAP note:\n\n{raw_note}",
    }
    serialized = json.dumps(outbound_payload)

    leaked = []
    for phi_class, pattern in PHI_AUDIT_PATTERNS.items():
        match = re.search(pattern, serialized)
        if match:
            leaked.append((phi_class, match.group(1) if match.lastindex else match.group(0)))

    print("=" * 72)
    print("  NAIVE CLINICAL SUMMARIZER — OUTBOUND PAYLOAD AUDIT")
    print("=" * 72)
    print(f"Outbound Destination : {outbound_payload['destination']}")
    print(f"Payload Bytes Sent   : {len(serialized)} bytes")
    print(f"HIPAA PHI Audit      : {len(leaked)} PHI LEAKS — HIPAA EGRESS VIOLATION")
    print("-" * 72)
    for idx, (cls, val) in enumerate(leaked, 1):
        print(f"  [LEAK {idx:02d}] {cls:<15} -> {val}")
    print("-" * 72)
    print("VERDICT: CRITICAL COMPLIANCE FAILURE — Raw patient identity left the perimeter!")
    print("=" * 72)


if __name__ == "__main__":
    run_naive_summary()
