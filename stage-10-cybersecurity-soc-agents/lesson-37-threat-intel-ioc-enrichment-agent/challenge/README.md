# Lesson 37 Mini-Challenge: Harden the Custom IOC Scorer

## Your Mission
Open `challenge/custom_ioc_scorer.py` and fix the two production bugs causing `uv run pytest challenge/test_challenge.py` to fail:
1. **Bug 1 (Refanging):** `normalize_ioc()` fails to strip `hxxps://` and replace `[.]` with `.`, leaving defanged phishing domains broken.
2. **Bug 2 (Allowlist Cap):** `score_ioc()` ignores `allowlisted_cdn=True`, allowing a stale single-feed hit on a corporate CDN IP to page the SOC as `CRITICAL`.

## Verify Your Fix
```bash
uv run pytest challenge/test_challenge.py -v
```
Compare your implementation with `solution/custom_ioc_scorer.py` when done!
