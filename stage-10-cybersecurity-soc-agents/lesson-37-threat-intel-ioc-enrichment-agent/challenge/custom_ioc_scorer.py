"""Starter file for Lesson 37 Mini-Challenge (contains 2 intentional bugs)."""


def normalize_ioc(raw: str) -> str:
    # TODO Bug 1: strip hxxp:// or hxxps://, replace [.] with ., drop URL paths, lowercase
    return raw.strip().lower()


def score_ioc(vt_hits: int, abuse_conf: int, allowlisted_cdn: bool = False) -> tuple[int, str]:
    raw_score = min(100, vt_hits * 2 + int(abuse_conf * 0.5))
    # TODO Bug 2: cap allowlisted_cdn scores at 10 and return SUPPRESS_FALSE_POSITIVE
    if raw_score >= 70:
        return raw_score, "CRITICAL_CONTAIN_AND_ESCALATE"
    if raw_score >= 30:
        return raw_score, "MONITOR_ANALYST_REVIEW"
    return raw_score, "SUPPRESS_FALSE_POSITIVE"
