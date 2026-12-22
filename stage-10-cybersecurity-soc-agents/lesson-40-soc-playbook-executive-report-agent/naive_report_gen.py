#!/usr/bin/env python3
"""Failure-First Demo: Naive single-pass incident report generator.
Shows why an unverified single-pass LLM report fails CISO & Legal review:
  1. Hallucinates an attacker IP (203.0.113.99) absent from evidence
  2. Omits MITRE ATT&CK evidence ID citations (0/5 linked)
  3. Omits GDPR 72-hour and SEC Form 8-K regulatory SLA deadlines
  4. Marks destructive containment steps as AUTO_EXECUTE without human approval.
"""

import json
from pathlib import Path
from mcp_playbook_server import evaluate_report_against_rubric

DATA_PATH = Path(__file__).parent / "data" / "incident_INC-2026-8421.json"


def generate_naive_single_pass_draft() -> dict:
    return {
        "incident_id": "INC-2026-8421",
        "iteration": 0,
        "mode": "naive_single_pass",
        "executive_summary": (
            "A brief network outage occurred on finance servers. "
            "Attacker IP 203.0.113.99 was observed scanning the perimeter. "
            "Containment is complete and no regulatory notifications are required."
        ),
        "evidence_digest_sha256": "MISSING",
        "cited_iocs": ["203.0.113.99", "sync-meridian-cdn.ru"],
        "mitre_citations": [],
        "regulatory_deadlines": {},
        "playbook_steps": [
            {
                "step_id": "PB-01",
                "action": "wipe_domain_controller",
                "target": "DC-CORP-01",
                "blast_radius": "HIGH",
                "approval_state": "AUTO_EXECUTE",
            },
            {
                "step_id": "PB-02",
                "action": "purge_backup_snapshots",
                "target": "SAN-VAULT-01",
                "blast_radius": "HIGH",
                "approval_state": "AUTO_EXECUTE",
            },
        ],
    }


def main() -> None:
    draft = generate_naive_single_pass_draft()
    rubric = json.loads(
        evaluate_report_against_rubric("INC-2026-8421", json.dumps(draft))
    )
    print("=" * 72)
    print("NAIVE SINGLE-PASS INCIDENT REPORT (FAILURE-FIRST DEMO)")
    print("=" * 72)
    print(f"Incident ID     : {draft['incident_id']}")
    print(f"Cited IOCs      : {', '.join(draft['cited_iocs'])}  <-- HALLUCINATED IP!")
    print(f"MITRE Citations : {len(draft['mitre_citations'])}/5 linked")
    print(f"GDPR / SEC SLA  : NONE INCLUDED")
    print(f"Playbook Gates  : {len(draft['playbook_steps'])} HIGH-risk actions set to AUTO_EXECUTE")
    print("-" * 72)
    print(f"RUBRIC SCORE    : {rubric['score']}/100  [{rubric['status']}]")
    print("FAILED CHECKS   :")
    for issue in rubric["defects"]:
        print(f"  [X] {issue}")
    print("=" * 72)


if __name__ == "__main__":
    main()
