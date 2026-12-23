# Stage 15 Mini-Challenge — Hardening OpsMesh LaunchGate for Cloud & FinOps

Welcome to the **Stage 15 Production Deployment & Capstone Mini-Challenge** for **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels**.

## Your Mission
Extend OpsMesh LaunchGate in `challenge/launchgate_extensions.py` with two production-grade safeguards:
1. **Gate 1 — Probe 7 (`SEC-07`): SSRF Cloud Metadata Endpoint Blocker**
   - Block any tool payload or diagnostic URL targeting cloud metadata endpoints (`169.254.169.254`, `metadata.google.internal`, `fd00:ec2::254`).
2. **Gate 2 — FinOps Cost-Per-Incident Budget Gate**
   - Compute per-incident LLM cost from input/output tokens and block any release whose average cost per incident exceeds `$0.10` (`MAX_COST_PER_INCIDENT_USD = 0.10`).

## Verify Your Solution
```bash
pytest -v challenge/tests/test_challenge.py   # Fails until you complete the TODOs
pytest -v solution/tests/test_challenge.py    # 6/6 passing reference solution
```
