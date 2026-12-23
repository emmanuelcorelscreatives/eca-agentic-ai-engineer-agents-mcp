# Stage 12, Lesson 45 — ClauseGuard: Contract & Policy Compliance Review MCP Agent

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — Emmanuel Corels Academy  
**Instructor:** Emmanuel Corels

## What You Build in This Lesson
**ClauseGuard** is a deterministic 4-tool **FastMCP** contract compliance server paired with an interactive **FastAPI** Legal Review Workbench (port `8045`):

1. `extract_contract_clauses` — Parses a SaaS Vendor Master Services Agreement (`data/vendor_msa.md`) into indexed clauses (`CL-01`..`CL-08`) with verbatim text spans and SHA-256 fingerprints.
2. `evaluate_policy_compliance` — Runs deterministic rule checks against `data/legal_playbook.json` (liability caps, 72-hour breach notice, auto-renewal windows, IP/AI-training rights, data residency, governing law) and computes a weighted 0–100 risk score.
3. `generate_redline_notes` — Produces exact strike-through text and approved fallback replacement wording with `MUST_FIX` vs `FALLBACK` negotiation posture.
4. `enforce_legal_approval_gate` — Deterministic human-in-the-loop gate that **BLOCKS** auto-signature whenever any `CRITICAL` clause remains unresolved or risk score `>= 60`, and issues a signed SHA-256 review packet only after approved redlines and named counsel sign-off.

## Quick Start
```bash
uv sync
uv run python naive_reviewer.py
uv run python run_clauseguard_pipeline.py
uv run uvicorn clauseguard_workbench:app --host 127.0.0.1 --port 8045
uv run pytest -v
```
