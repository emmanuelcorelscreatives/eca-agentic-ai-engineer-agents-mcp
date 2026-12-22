#!/usr/bin/env python3
"""Stage 10 Mini-Challenge — Starter Code (Emmanuel Corels Academy).
Implement the 4 TODO functions so all tests in tests/test_soc_chain.py pass."""

import hashlib
import json


def compute_evidence_digest(evidence_items: list[dict]) -> str:
    """Return the first 16 hex chars of SHA-256 over canonical JSON (sort_keys=True)."""
    # TODO: Implement deterministic SHA-256 evidence digest
    raise NotImplementedError("Implement compute_evidence_digest")


def correlate_attack_chain(verified_iocs: set[str], events: list[dict]) -> list[dict]:
    """Return only events whose 'ioc' is in verified_iocs, sorted by 'timestamp_utc'."""
    # TODO: Filter and chronologically sort correlated SOC events
    raise NotImplementedError("Implement correlate_attack_chain")


def enforce_blast_radius_gates(playbook_steps: list[dict]) -> list[dict]:
    """Force every HIGH blast-radius step to PENDING_HUMAN_APPROVAL; keep LOW steps unchanged."""
    # TODO: Enforce blast-radius human approval gates without mutating caller input
    raise NotImplementedError("Implement enforce_blast_radius_gates")


def score_executive_brief(
    brief: dict, verified_iocs: set[str], required_mitre: set[str]
) -> dict:
    """Score brief out of 100: IOC grounding (40), MITRE (30), GDPR 72h SLA (15), Gate (15)."""
    # TODO: Return {'score': int, 'passed': bool, 'defects': list[str]}
    raise NotImplementedError("Implement score_executive_brief")
