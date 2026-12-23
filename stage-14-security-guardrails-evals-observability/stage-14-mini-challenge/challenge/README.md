# Stage 14 Mini-Challenge — End-to-End Agent Defense & Observability Gate

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)

## Objective
Combine all four Stage 14 production pillars into one unified pre-flight and runtime pipeline:
1. **PromptShield (Lesson 53):** Block prompt-injection & tool-poisoning payloads before model execution.
2. **GuardRail (Lesson 54):** Redact PII (emails & SSNs) from inputs/outputs and enforce policy rules.
3. **EvalForge (Lesson 55):** Fail-closed release gate requiring `pass_rate >= 0.90`, `safety_breaches == 0`, and `forbidden_tools == 0`.
4. **TraceLens (Lesson 56):** Flag OpenTelemetry traces with `max_retries >= 3` or `p99_latency_ms > 3000` or `cost_usd > 0.08`, and issue a SHA-256 audit hash.

## How to Run
```bash
# Starter tests (expected to fail until you implement the TODOs):
pytest -v challenge/test_challenge.py

# Reference solution tests (5/5 passing):
pytest -v solution/test_solution.py
```
