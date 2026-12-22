#!/usr/bin/env python3
"""Naive single-feed regex SOC triage script (Failure-First Demo)."""

import json
import re
from pathlib import Path

SOC_ENV = Path(__file__).resolve().parent / "soc_env"


def run_naive_triage() -> None:
    batch = json.loads((SOC_ENV / "alerts" / "incoming_batch.json").read_text(encoding="utf-8"))
    db = json.loads((SOC_ENV / "feeds" / "threat_intel_db.json").read_text(encoding="utf-8"))

    print(f"=== NAIVE SINGLE-FEED TRIAGE ({batch['batch_id']}) ===")
    false_positives = 0
    missed_iocs = 0

    for alert in batch["raw_alerts"]:
        raw = alert["raw_indicator"]
        if not re.fullmatch(r"[a-zA-Z0-9.-]+", raw):
            missed_iocs += 1
            print(f"[PARSE_MISS]    {alert['alert_id']} | {raw} -> SKIPPED (FALSE NEGATIVE: C2 slipped past!)")
            continue

        rec = db["indicators"].get(raw)
        if rec and rec["vt_detections"] >= 1:
            if raw in db["allowlisted_cdns"]:
                false_positives += 1
                print(f"[CRITICAL PAGE] {alert['alert_id']} | {raw} -> BLOCKED (FALSE POSITIVE: Fastly CDN!)")
            else:
                print(f"[CRITICAL PAGE] {alert['alert_id']} | {raw} -> UNCORRELATED SINGLE ALERT")

    print("-" * 74)
    print(f"SUMMARY: {false_positives} FALSE POSITIVE (CDN outage risk) | {missed_iocs} FALSE NEGATIVE (active phishing/C2 missed)")


if __name__ == "__main__":
    run_naive_triage()
