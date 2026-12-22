# Stage 10 Mini-Challenge: End-to-End SOC Incident Chain & Rubric Gate

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — **Emmanuel Corels Academy**

## Challenge Objective
Unify the four Stage 10 SOC agent patterns (**ThreatPulse**, **PhishLens**, **LogChronicle**, and **PlaybookForge**) into a single deterministic verification pipeline:
1. **`compute_evidence_digest(evidence_items)`** — return the first 16 hex chars of the canonical SHA-256 digest (`sort_keys=True`).
2. **`correlate_attack_chain(iocs, events)`** — filter events matching any verified IOC and sort them chronologically by `timestamp_utc`.
3. **`enforce_blast_radius_gates(playbook_steps)`** — rewrite any `HIGH` blast-radius step whose `approval_state` is `AUTO_EXECUTE` to `PENDING_HUMAN_APPROVAL` while leaving `LOW` steps untouched.
4. **`score_executive_brief(brief, evidence_iocs, required_mitre)`** — score out of 100 (IOC grounding 40 pts, MITRE coverage 30 pts, GDPR 72h SLA 15 pts, Blast-Radius Gate 15 pts) and return `{"score": int, "passed": bool, "defects": list[str]}` with pass threshold `>= 90` and zero defects.

## How to Run
```bash
# 1. Run starter tests (expected to fail until you implement TODOs)
cd challenge && pytest -v

# 2. Verify reference solution (all 6 tests passing)
cd ../solution && pytest -v
```
