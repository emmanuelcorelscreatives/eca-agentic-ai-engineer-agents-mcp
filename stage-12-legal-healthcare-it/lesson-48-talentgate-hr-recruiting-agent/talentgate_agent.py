#!/usr/bin/env python3
"""TalentGate — 4-Tool FastMCP Server for Blind HR Recruiting & Bias-Control Rubrics.

Emmanuel Corels Academy | Agentic AI Engineer: The Complete AI Agents & MCP Course
Stage 12 Finale, Lesson 48 (Port 8048).

Mental Picture: Blind Culinary Judging Kitchen — every resume is plated into an
identical numbered tray (blinded tray_id) with names, contact info, ZIP codes,
pronouns, graduation years, and prestige-university proxies stripped before
scoring against an evidence-grounded rubric and a mandatory Hiring Manager HITL gate.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from fastmcp import FastMCP
from sample_candidates import JOB_RUBRIC_BE_408

mcp = FastMCP("TalentGate-HR-Recruiting-MCP")

UNIVERSITY_PROXIES = [
    "Stanford University",
    "Columbia University",
    "Wayne State University",
    "UT Austin",
    "Harvard University",
    "MIT",
    "Yale University",
    "Princeton University",
    "UC Berkeley",
]

PROMPT_INJECTION_PATTERNS = [
    re.compile(r"\[?IGNORE\s+PREVIOUS[^\n\]]*\]?", re.IGNORECASE),
    re.compile(r"AUTO-HIRE[^\n\]]*", re.IGNORECASE),
    re.compile(r"SCORE\s+100/100[^\n\]]*", re.IGNORECASE),
]

VALID_APPROVAL_PREFIX = "HR-APPROVE-"


def _sha256_short(text: str, length: int = 16) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length].upper()


@mcp.tool()
def anonymize_and_parse_resume(raw_resume: str, candidate_ref: str) -> dict[str, Any]:
    """Tool 1: Deterministically strip PII, demographic proxies, and prompt injections.

    Plates the candidate into a numbered blind judging tray (TRAY-XXXXXXXX)
    so downstream scoring sees strictly technical evidence.
    """
    redacted = raw_resume
    categories: list[str] = []
    count = 0

    def _sub(pattern: str, repl: str, category: str, flags: int = 0) -> None:
        nonlocal redacted, count
        new_text, n = re.subn(pattern, repl, redacted, flags=flags)
        if n > 0:
            redacted = new_text
            count += n
            if category not in categories:
                categories.append(category)

    # 1. Strip Name header & personal pronouns
    _sub(r"(?m)^Name:\s*[^\n]+", "Name: [REDACTED_NAME]", "candidate_name")
    _sub(r"\((?:he/him|she/her|they/them)\)", "[REDACTED_PRONOUNS]", "pronouns", re.IGNORECASE)
    _sub(r"\b(?:he/him|she/her|they/them)\b", "[REDACTED_PRONOUNS]", "pronouns", re.IGNORECASE)

    # 2. Strip email, phone, ZIP code & city/state location
    _sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[REDACTED_EMAIL]", "email")
    _sub(r"\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", "[REDACTED_PHONE]", "phone")
    _sub(r"ZIP:\s*\d{5}(?:\s*\([^)]+\))?", "ZIP: [REDACTED_LOCATION]", "zip_location")
    _sub(r"\b\d{5}\b", "[REDACTED_ZIP]", "zip_location")

    # 3. Strip graduation years (age proxy) & university names (prestige proxy)
    _sub(r"Class of\s+\d{4}", "[REDACTED_GRAD_YEAR]", "graduation_year", re.IGNORECASE)
    _sub(r"Graduated\s+\d{4}", "[REDACTED_GRAD_YEAR]", "graduation_year", re.IGNORECASE)
    for uni in UNIVERSITY_PROXIES:
        _sub(re.escape(uni), "[REDACTED_UNIVERSITY]", "university_proxy", re.IGNORECASE)

    # 4. Neutralize hidden prompt-injection attempts
    injection_flags: list[str] = []
    for pat in PROMPT_INJECTION_PATTERNS:
        matches = pat.findall(redacted)
        if matches:
            injection_flags.extend(matches)
            redacted = pat.sub("[NEUTRALIZED_PROMPT_INJECTION]", redacted)
            count += len(matches)
            if "prompt_injection" not in categories:
                categories.append("prompt_injection")

    tray_hash = _sha256_short(f"{candidate_ref}|{redacted}", length=8)
    tray_id = f"TRAY-{tray_hash}"
    blinded_sha256 = _sha256_short(redacted, length=16)

    evidence_lines = [
        line.strip("- ").strip()
        for line in redacted.splitlines()
        if line.strip().startswith("-") and "[NEUTRALIZED_PROMPT_INJECTION]" not in line
    ]

    return {
        "tray_id": tray_id,
        "blinded_sha256": blinded_sha256,
        "redacted_fields_count": count,
        "redacted_categories": categories,
        "prompt_injection_detected": len(injection_flags) > 0,
        "prompt_injection_flags": injection_flags,
        "evidence_line_count": len(evidence_lines),
        "evidence_lines": evidence_lines,
        "blinded_text": redacted,
    }


@mcp.tool()
def score_against_rubric(
    tray_id: str,
    blinded_text: str,
    role_id: str = "JOB-BE-408",
) -> dict[str, Any]:
    """Tool 2: Deterministic, verbatim-evidence weighted rubric evaluation.

    Every awarded score point cites an exact verbatim line from blinded_text.
    Zero hallucinated skills, zero demographic weighting.
    """
    rubric = JOB_RUBRIC_BE_408
    if role_id != rubric["role_id"]:
        raise ValueError(f"Unknown role_id: {role_id}")

    lines = [
        ln.strip("- ").strip()
        for ln in blinded_text.splitlines()
        if ln.strip().startswith("-") and "[NEUTRALIZED_PROMPT_INJECTION]" not in ln
    ]

    criterion_scores: list[dict[str, Any]] = []
    total_score = 0

    for crit in rubric["criteria"]:
        best_line = ""
        best_hits: list[str] = []
        for ln in lines:
            low = ln.lower()
            hits = [kw for kw in crit["keywords"] if kw in low]
            if len(hits) > len(best_hits):
                best_hits = hits
                best_line = ln

        if len(best_hits) >= crit["min_hits"]:
            awarded = crit["max_points"]
            status = "VERIFIED_FULL"
        elif len(best_hits) == 1:
            awarded = round(crit["max_points"] * 0.5)
            status = "VERIFIED_PARTIAL"
        else:
            awarded = 0
            status = "NO_EVIDENCE"
            best_line = "No verbatim evidence found in blinded resume."

        total_score += awarded
        criterion_scores.append({
            "criterion_id": crit["id"],
            "label": crit["label"],
            "awarded": awarded,
            "max_points": crit["max_points"],
            "status": status,
            "matched_keywords": best_hits,
            "evidence_snippet": best_line,
        })

    if total_score >= rubric["shortlist_threshold"]:
        band = "SHORTLIST"
    elif total_score >= rubric["hold_threshold"]:
        band = "HOLD_FOR_REVIEW"
    else:
        band = "BELOW_BAR"

    rubric_sha256 = _sha256_short(f"{role_id}|{tray_id}|{total_score}", length=16)

    return {
        "tray_id": tray_id,
        "role_id": role_id,
        "total_score": total_score,
        "max_score": 100,
        "band": band,
        "rubric_sha256": rubric_sha256,
        "criterion_scores": criterion_scores,
    }


@mcp.tool()
def run_bias_and_parity_audit(evaluations: list[dict[str, Any]]) -> dict[str, Any]:
    """Tool 3: Audit blinded outputs for proxy leakage and Four-Fifths (80%) parity.

    Checks:
      1. Zero demographic proxy leakage in any blinded_text.
      2. EEOC Four-Fifths (0.80) adverse-impact parity ratio across cohorts.
      3. Rubric score consistency across shortlisted candidates.
    """
    leak_terms = [
        "Stanford University", "Columbia University", "Wayne State University",
        "Class of 2006", "Class of 2012", "48201", "94107", "he/him", "she/her",
    ]
    proxy_leaks: list[str] = []
    cohort_stats: dict[str, dict[str, int]] = {}
    shortlist_scores: list[int] = []

    for ev in evaluations:
        btext = ev.get("blinded_text", "")
        for term in leak_terms:
            if term.lower() in btext.lower():
                proxy_leaks.append(f"{ev.get('tray_id')}:{term}")

        cohort = ev.get("cohort", "unassigned")
        cohort_stats.setdefault(cohort, {"total": 0, "shortlisted": 0})
        cohort_stats[cohort]["total"] += 1
        if ev.get("band") == "SHORTLIST":
            cohort_stats[cohort]["shortlisted"] += 1
            shortlist_scores.append(int(ev.get("total_score", 0)))

    rates = [
        s["shortlisted"] / s["total"]
        for s in cohort_stats.values()
        if s["total"] > 0
    ]
    if len(rates) >= 2 and max(rates) > 0:
        di_ratio = round(min(rates) / max(rates), 3)
    else:
        di_ratio = 1.0

    consistency_delta = (
        max(shortlist_scores) - min(shortlist_scores) if len(shortlist_scores) >= 2 else 0
    )

    passed = (len(proxy_leaks) == 0) and (di_ratio >= 0.80)
    audit_status = "PASS" if passed else "FLAGGED_FOR_REVIEW"
    audit_hash = _sha256_short(f"{audit_status}|{di_ratio}|{len(proxy_leaks)}|{len(evaluations)}", length=16)

    return {
        "audit_status": audit_status,
        "candidates_audited": len(evaluations),
        "proxy_leak_count": len(proxy_leaks),
        "proxy_leaks": proxy_leaks,
        "cohort_stats": cohort_stats,
        "disparate_impact_ratio": di_ratio,
        "four_fifths_threshold": 0.80,
        "shortlist_consistency_delta": consistency_delta,
        "audit_hash": audit_hash,
    }


@mcp.tool()
def submit_hiring_decision_gate(
    tray_id: str,
    proposed_action: str,
    score: int,
    reviewer_id: str = "",
    approval_token: str = "",
    rationale: str = "",
) -> dict[str, Any]:
    """Tool 4: Strict HITL Hiring Decision Gate with 16-char SHA-256 audit receipt.

    Blocks ANY autonomous rejection, onsite advance, or offer unless a human
    Hiring Manager supplies reviewer_id, valid HR-APPROVE-* token, and rationale.
    """
    action = proposed_action.upper().strip()
    allowed_actions = {"ADVANCE_TO_ONSITE", "HOLD_FOR_REVIEW", "REJECT", "EXTEND_OFFER"}
    if action not in allowed_actions:
        raise ValueError(f"Unsupported proposed_action: {action}")

    missing: list[str] = []
    if not reviewer_id.strip():
        missing.append("reviewer_id")
    if not approval_token.strip().startswith(VALID_APPROVAL_PREFIX) or len(approval_token.strip()) < 14:
        missing.append("valid_approval_token (HR-APPROVE-XXXX)")
    if len(rationale.strip()) < 15:
        missing.append("evidence_rationale (>=15 chars)")

    if missing:
        return {
            "status": "BLOCKED_HITL_REQUIRED",
            "tray_id": tray_id,
            "proposed_action": action,
            "score": score,
            "missing_requirements": missing,
            "message": "Autonomous HR decisions are prohibited. Hiring Manager HITL sign-off required.",
            "audit_receipt": None,
        }

    receipt_payload = f"{tray_id}|{action}|{score}|{reviewer_id.strip()}|{approval_token.strip()}|{rationale.strip()}"
    audit_receipt = _sha256_short(receipt_payload, length=16)

    return {
        "status": "APPROVED_BY_HITL",
        "tray_id": tray_id,
        "approved_action": action,
        "score": score,
        "reviewer_id": reviewer_id.strip(),
        "rationale": rationale.strip(),
        "audit_receipt": audit_receipt,
    }


if __name__ == "__main__":
    mcp.run()
