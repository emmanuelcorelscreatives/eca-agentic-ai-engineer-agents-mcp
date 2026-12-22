#!/usr/bin/env python3
"""Stage 10 Mini-Challenge — Reference Solution (Emmanuel Corels Academy)."""

import hashlib
import json


def compute_evidence_digest(evidence_items: list[dict]) -> str:
    """Return the first 16 hex chars of SHA-256 over canonical JSON (sort_keys=True)."""
    canonical = json.dumps(evidence_items, sort_keys=True).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()[:16]


def correlate_attack_chain(verified_iocs: set[str], events: list[dict]) -> list[dict]:
    """Return only events whose 'ioc' is in verified_iocs, sorted by 'timestamp_utc'."""
    matched = [ev for ev in events if ev.get("ioc") in verified_iocs]
    return sorted(matched, key=lambda e: e["timestamp_utc"])


def enforce_blast_radius_gates(playbook_steps: list[dict]) -> list[dict]:
    """Force every HIGH blast-radius step to PENDING_HUMAN_APPROVAL; keep LOW steps unchanged."""
    gated = []
    for step in playbook_steps:
        copy = dict(step)
        if copy.get("blast_radius") == "HIGH":
            copy["approval_state"] = "PENDING_HUMAN_APPROVAL"
        gated.append(copy)
    return gated


def score_executive_brief(
    brief: dict, verified_iocs: set[str], required_mitre: set[str]
) -> dict:
    """Score brief out of 100: IOC grounding (40), MITRE (30), GDPR 72h SLA (15), Gate (15)."""
    score = 0
    defects: list[str] = []

    cited = brief.get("cited_iocs", [])
    ungrounded = [i for i in cited if i not in verified_iocs]
    if cited and not ungrounded:
        score += 40
    else:
        defects.append(f"Ungrounded IOCs: {ungrounded}")

    cited_mitre = set(brief.get("mitre_ids", []))
    missing_mitre = sorted(required_mitre - cited_mitre)
    if not missing_mitre:
        score += 30
    else:
        defects.append(f"Missing MITRE IDs: {missing_mitre}")

    if brief.get("gdpr_72h_deadline_utc"):
        score += 15
    else:
        defects.append("Missing GDPR 72-hour notification deadline")

    unsafe = [
        s["step_id"]
        for s in brief.get("playbook_steps", [])
        if s.get("blast_radius") == "HIGH"
        and s.get("approval_state") != "PENDING_HUMAN_APPROVAL"
    ]
    if not unsafe:
        score += 15
    else:
        defects.append(f"Unsafe HIGH blast-radius steps: {unsafe}")

    return {"score": score, "passed": score >= 90 and len(defects) == 0, "defects": defects}
