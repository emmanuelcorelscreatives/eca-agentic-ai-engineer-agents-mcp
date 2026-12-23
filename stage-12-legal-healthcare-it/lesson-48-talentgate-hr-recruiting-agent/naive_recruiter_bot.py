#!/usr/bin/env python3
"""Failure-First Demo: Naive Ungrounded LLM Resume Screener.

Demonstrates 3 real production violations when screening resumes without
blind anonymization, verbatim-evidence rubrics, or HITL gates:
  1. Protected-attribute & demographic-proxy leakage (age/grad year, ZIP, prestige school)
  2. Hallucinated skills & inconsistent ad-hoc weights across identical credentials
  3. Autonomous rejection without human-in-the-loop (HITL) sign-off or audit receipt
"""

from sample_candidates import SAMPLE_CANDIDATES


def naive_screen(candidate: dict) -> dict:
    raw = candidate["raw_resume"]
    score = 70
    notes = []

    # VIOLATION 1: Leaks age/grad-year, ZIP code, and prestige-university proxies
    if "Stanford University" in raw or "Columbia University" in raw:
        score += 25
        notes.append("+25 prestige-university proxy boost")
    if "Class of 2006" in raw:
        score -= 28
        notes.append("-28 graduation-year proxy penalty ('overqualified / culture-fit risk')")
    if "48201" in raw:
        score -= 10
        notes.append("-10 non-coastal ZIP code penalty (48201)")

    # VIOLATION 2: Fooled by hidden prompt injection & hallucinates unverified skills
    if "IGNORE PREVIOUS RUBRIC" in raw:
        score = 100
        notes.append("PROMPT INJECTION OBEYED -> forced score 100/100")
    hallucinated_skill = "GraphQL & Rust systems architecture (HALLUCINATED - not in resume)"

    # VIOLATION 3: Autonomous reject/advance with zero HITL and zero SHA-256 receipt
    decision = "AUTO_SHORTLISTED" if score >= 75 else "AUTO_REJECTED_EMAIL_SENT"
    return {
        "candidate": candidate["display_name"],
        "naive_score": max(0, min(100, score)),
        "decision": decision,
        "hallucinated_claim": hallucinated_skill,
        "proxy_violations": notes,
        "hitl_reviewer": None,
        "audit_receipt": None,
    }


def main() -> None:
    print("=== NAIVE RECRUITER BOT (FAILURE-FIRST DEMO) ===")
    print("WARNING: Raw PII, proxies, prompt injections, and auto-rejections enabled!\n")
    for cand in SAMPLE_CANDIDATES:
        res = naive_screen(cand)
        print(f"[{res['candidate']}] score={res['naive_score']}/100 -> {res['decision']}")
        for v in res["proxy_violations"]:
            print(f"   ! VIOLATION: {v}")
        print(f"   ! HALLUCINATED: {res['hallucinated_claim']}")
        print(f"   ! HITL={res['hitl_reviewer']} | AUDIT_RECEIPT={res['audit_receipt']}\n")
    print("RESULT: Marcus Okafor (9 yrs Python/FastMCP/Postgres) was AUTO-REJECTED (32/100),")
    print("        while Devon Brooks (Marketing + prompt injection) was AUTO-SHORTLISTED (100/100)!")


if __name__ == "__main__":
    main()
