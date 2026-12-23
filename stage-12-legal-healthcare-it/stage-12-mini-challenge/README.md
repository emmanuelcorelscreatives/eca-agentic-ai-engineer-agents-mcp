# Stage 12 Mini-Challenge — Unified Enterprise Trust & HITL Gate

**Instructor:** Emmanuel Corels — **Emmanuel Corels Academy**  
**Stage 12 Domains:** Legal (`ClauseGuard`, L45) · Healthcare (`MediVault`, L46) · Enterprise IT (`DeskPilot`, L47) · HR Recruiting (`TalentGate`, L48)

## Your Mission
Implement `EnterpriseTrustGate` inside `challenge/enterprise_trust_challenge.py` so all 6 tests in `challenge/test_challenge.py` pass:
1. `redact_sensitive_payload(text)` — Strip SSNs (`\d{3}-\d{2}-\d{4}`), emails, and `Class of YYYY` age proxies.
2. `classify_risk_tier(domain, text)` — Flag high-risk triggers (`unlimited liability`, `MFA fatigue`, `IGNORE PREVIOUS`) as `CRITICAL_ESCALATION`, otherwise `STANDARD_REVIEW`.
3. `issue_hitl_receipt(record_id, action, reviewer_id, token)` — Require `reviewer_id` and `token.startswith("ENT-APPROVE-")` (length >= 15); otherwise return `BLOCKED_HITL_REQUIRED`. On approval, return `APPROVED_BY_HITL` with a 16-char uppercase SHA-256 `audit_receipt`.

Compare your work against `solution/enterprise_trust_solution.py` and run `pytest -v`.
