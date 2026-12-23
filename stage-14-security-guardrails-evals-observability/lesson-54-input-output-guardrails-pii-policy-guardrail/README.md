# Lesson 54 — GuardRail: Input/Output Guardrails, PII Scrubbing, Secret Redaction & Tool-Policy Enforcement (Port 8054)

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Stage:** Stage 14 — Security Guardrails, Evals & Observability  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)

## Four Fail-Closed FastMCP Guardrail Tools
1. `scrub_and_classify_input` — Luhn-verified credit cards, SSNs, emails, phones, MRN/CUST IDs -> `PII-TOKEN-*` & `SCRUB-*`
2. `redact_output_secrets` — API keys, JWTs, Bearer tokens, PEM private keys, DB DSNs -> `[REDACTED:*:POLICY-SEC-*]` & `REDACT-*`
3. `enforce_tool_policy` — RBAC + parameter refund caps + read-only scope + dual-key `POL-APPROVE-*` -> `POLICY-*`
4. `execute_guarded_tool` — Full pipeline + SHA-256 tamper-evident compliance audit chain + idempotency -> `GUARD-*`

## Quick Start
```bash
pip install -r requirements.txt
python3 naive_support_agent.py
python3 run_guardrail_pipeline.py
python3 guardrail_workbench.py  # http://127.0.0.1:8054
pytest -v test_guardrail.py
```
