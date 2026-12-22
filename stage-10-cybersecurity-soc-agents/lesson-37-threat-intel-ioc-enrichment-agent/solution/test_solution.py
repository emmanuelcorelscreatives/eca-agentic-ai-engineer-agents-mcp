"""Passing reference tests for Lesson 37 Mini-Challenge Solution."""

from solution.custom_ioc_scorer import normalize_ioc, score_ioc


def test_refangs_obfuscated_phishing_url():
    assert normalize_ioc("hxxps://login-microsoft-sec[.]support/auth") == "login-microsoft-sec.support"


def test_caps_allowlisted_cdn_ip_to_suppress():
    score, verdict = score_ioc(vt_hits=25, abuse_conf=60, allowlisted_cdn=True)
    assert score <= 10
    assert verdict == "SUPPRESS_FALSE_POSITIVE"
