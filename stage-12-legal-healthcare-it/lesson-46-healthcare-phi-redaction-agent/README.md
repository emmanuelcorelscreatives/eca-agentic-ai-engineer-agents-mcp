# Lesson 46 — MediVault: Privacy-First Healthcare Intake & Clinical Note Summarization MCP Agent

**Stage 12: Industry Track 4 — Legal, Compliance, Healthcare & Enterprise IT Agents**
**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — Emmanuel Corels Academy
**Instructor:** Emmanuel Corels

## What You Build
**MediVault** is a deterministic 4-tool **FastMCP** healthcare intake and clinical note summarization agent paired with an interactive **FastAPI** Healthcare Privacy Workbench on port `8046`:

1. `scan_and_redact_phi` — Deterministic HIPAA Safe Harbor PII/PHI scanner (Name, DOB, SSN, MRN, Phone, Email, Home Address, Insurance ID) that locks raw identifiers in a local-only vault behind reversible tokens (`[NAME_01]`, `[SSN_01]`, etc.) with a SHA-256 audit hash.
2. `verify_zero_phi_egress_gate` — Outbound privacy gate that **BLOCKS** any payload containing even 1 surviving PHI identifier, or issues a signed `CLEARED_FOR_EGRESS` token when `0` PHI remains.
3. `generate_deidentified_soap_note` — Structures egress-cleared clinical notes into a **SOAP** note (`Subjective`, `Objective`, `Assessment`, `Plan`) with exact vitals and prominent `Penicillin — Anaphylaxis` allergy alerting.
4. `enforce_clinician_signoff_gate` — Human-in-the-loop gate that blocks autonomous EHR writes (`PENDING_CLINICIAN_REVIEW`) until a licensed clinician approves (`CLINICIAN_APPROVED` + SHA-256 receipt + optional local re-hydration inside the trusted boundary).

## Commands Covered
```bash
uv sync
uv run python naive_clinical_summarizer.py
uv run python run_medivault_pipeline.py
uv run uvicorn medivault_workbench:app --host 127.0.0.1 --port 8046
uv run pytest -v
```

> **Note:** `patient_intake_raw.txt` contains 100% synthetic fictional test data created strictly for educational demonstration.
