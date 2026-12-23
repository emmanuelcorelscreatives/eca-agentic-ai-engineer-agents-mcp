# Lesson 48: TalentGate — HR Recruiting & Technical Resume-Screening MCP Agent (Stage 12 Finale)

**Instructor:** Emmanuel Corels — **Emmanuel Corels Academy**  
**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course (Stage 12 Finale)  
**Port:** `8048`

## Everyday Analogy: The Blind Culinary Judging Kitchen
Every candidate resume is plated into an identical numbered tray (`TRAY-XXXXXXXX`) with names, contact info, ZIP codes, pronouns, graduation years, and prestige-university proxies stripped before independent rubric scoring and a mandatory Hiring Manager Human-in-the-Loop (HITL) decision gate.

## Architecture (4-Tool FastMCP Server)
1. `anonymize_and_parse_resume` — Deterministically strips PII, demographic proxies, and hidden prompt-injection payloads.
2. `score_against_rubric` — Evidence-grounded 100-point technical rubric (`JOB-BE-408`); every awarded point cites a verbatim resume line.
3. `run_bias_and_parity_audit` — Verifies zero proxy leakage and enforces the EEOC Four-Fifths (`>= 0.80`) parity threshold across cohorts.
4. `submit_hiring_decision_gate` — Hard-blocks autonomous rejections/offers without a verified Hiring Manager `reviewer_id`, `HR-APPROVE-*` token, and rationale; emits a 16-character SHA-256 audit receipt.

## Quickstart
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 naive_recruiter_bot.py
python3 run_talentgate_pipeline.py
pytest -v
uvicorn talentgate_workbench:app --host 127.0.0.1 --port 8048
```
