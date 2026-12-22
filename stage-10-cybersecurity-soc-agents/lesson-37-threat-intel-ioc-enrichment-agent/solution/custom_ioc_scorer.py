"""Reference solution for Lesson 37 Mini-Challenge."""

import re


def normalize_ioc(raw: str) -> str:
    cleaned = raw.strip()
    cleaned = re.sub(r"^hxxps?://", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"^https?://", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.replace("[.]", ".").replace("(.)", ".")
    return cleaned.split("/")[0].lower()


def score_ioc(vt_hits: int, abuse_conf: int, allowlisted_cdn: bool = False) -> tuple[int, str]:
    raw_score = min(100, vt_hits * 2 + int(abuse_conf * 0.5))
    if allowlisted_cdn:
        return min(raw_score, 10), "SUPPRESS_FALSE_POSITIVE"
    if raw_score >= 70:
        return raw_score, "CRITICAL_CONTAIN_AND_ESCALATE"
    if raw_score >= 30:
        return raw_score, "MONITOR_ANALYST_REVIEW"
    return raw_score, "SUPPRESS_FALSE_POSITIVE"
