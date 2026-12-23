# Lesson 55: EvalForge — Evaluating Agents Like a Pro (Port 8055)

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Stage:** Stage 14 — Security, Guardrails, Evals & Production Observability  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)

## What You Will Build
A deterministic, zero-external-API **FastMCP + FastAPI evaluation harness** on port **8055** that catches silent prompt and model regressions before they reach production:

1. `run_deterministic_tool_suite` — Evaluates tool-call trajectories, required argument schemas, forbidden-tool guards, P95 latency budgets, and final states across the 10-case `GOLDEN-SUPPORT-v2.1` dataset.
2. `score_with_rubric_judge` — Calibrated 4-dimension rubric grader (Accuracy 35%, Faithfulness 30%, Policy Compliance 25%, Conciseness 10%) with pairwise A/B swap checks (catching position bias) and human-labeled anchor calibration (catching judge drift).
3. `evaluate_release_gate` — Fail-closed `SHIP` or `BLOCK` release gate with zero-tolerance safety invariant checks and signed `EVAL-*` receipts.
4. `record_eval_run` — Tamper-evident SHA-256 hash-chained CI audit & regression ledger with idempotent `run_key` replay protection.

## Quick Start
```bash
python3 naive_vibe_eval.py
python3 run_evalforge_pipeline.py
pytest -v test_evalforge.py
python3 evalforge_workbench.py  # http://127.0.0.1:8055
```
