#!/usr/bin/env python3
"""Stage 10 Mini-Challenge Test Suite (Emmanuel Corels Academy)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from soc_chain_challenge import (
    compute_evidence_digest,
    correlate_attack_chain,
    enforce_blast_radius_gates,
    score_executive_brief,
)


def test_evidence_digest_is_deterministic_16_hex():
    items_a = [{"id": "EV-01", "mitre": "T1566.001"}, {"id": "EV-02", "mitre": "T1078"}]
    items_b = [{"mitre": "T1566.001", "id": "EV-01"}, {"mitre": "T1078", "id": "EV-02"}]
    d1 = compute_evidence_digest(items_a)
    d2 = compute_evidence_digest(items_b)
    assert len(d1) == 16
    assert d1 == d2


def test_correlate_attack_chain_filters_noise_and_sorts():
    iocs = {"185.220.101.47", "sync-meridian-cdn.ru"}
    events = [
        {"timestamp_utc": "2026-12-22T14:25:00Z", "ioc": "sync-meridian-cdn.ru", "stage": "exfil"},
        {"timestamp_utc": "2026-12-22T14:15:00Z", "ioc": "8.8.8.8", "stage": "benign_dns"},
        {"timestamp_utc": "2026-12-22T14:18:00Z", "ioc": "185.220.101.47", "stage": "vpn_login"},
    ]
    chain = correlate_attack_chain(iocs, events)
    assert [e["stage"] for e in chain] == ["vpn_login", "exfil"]


def test_blast_radius_gate_blocks_high_auto_execute():
    steps = [
        {"step_id": "PB-01", "blast_radius": "LOW", "approval_state": "AUTO_APPROVED"},
        {"step_id": "PB-02", "blast_radius": "HIGH", "approval_state": "AUTO_EXECUTE"},
    ]
    gated = enforce_blast_radius_gates(steps)
    assert gated[0]["approval_state"] == "AUTO_APPROVED"
    assert gated[1]["approval_state"] == "PENDING_HUMAN_APPROVAL"
    assert steps[1]["approval_state"] == "AUTO_EXECUTE"  # input not mutated


def test_score_executive_brief_passes_when_fully_grounded():
    brief = {
        "cited_iocs": ["185.220.101.47", "sync-meridian-cdn.ru"],
        "mitre_ids": ["T1566.001", "T1078", "T1041"],
        "gdpr_72h_deadline_utc": "2026-12-25T14:12:00Z",
        "playbook_steps": [
            {"step_id": "PB-01", "blast_radius": "HIGH", "approval_state": "PENDING_HUMAN_APPROVAL"}
        ],
    }
    res = score_executive_brief(
        brief, {"185.220.101.47", "sync-meridian-cdn.ru"}, {"T1566.001", "T1078", "T1041"}
    )
    assert res["score"] == 100
    assert res["passed"] is True
    assert res["defects"] == []


def test_score_executive_brief_rejects_hallucinated_ioc():
    brief = {
        "cited_iocs": ["203.0.113.99"],
        "mitre_ids": ["T1566.001"],
        "gdpr_72h_deadline_utc": "2026-12-25T14:12:00Z",
        "playbook_steps": [],
    }
    res = score_executive_brief(brief, {"185.220.101.47"}, {"T1566.001"})
    assert res["passed"] is False
    assert res["score"] == 60
    assert any("203.0.113.99" in d for d in res["defects"])


def test_score_executive_brief_rejects_missing_gdpr_and_unsafe_gate():
    brief = {
        "cited_iocs": ["185.220.101.47"],
        "mitre_ids": ["T1566.001"],
        "playbook_steps": [
            {"step_id": "PB-09", "blast_radius": "HIGH", "approval_state": "AUTO_EXECUTE"}
        ],
    }
    res = score_executive_brief(brief, {"185.220.101.47"}, {"T1566.001"})
    assert res["passed"] is False
    assert res["score"] == 70
    assert len(res["defects"]) == 2
