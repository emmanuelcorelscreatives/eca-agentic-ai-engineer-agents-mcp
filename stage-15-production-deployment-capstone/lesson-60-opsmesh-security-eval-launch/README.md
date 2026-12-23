# Lesson 60 — OpsMesh LaunchGate (Flagship Capstone Part 2, Port 8060)

**Stage 15, Lesson 60 (Final Core Lesson #60 of 60)** of *Agentic AI Engineer: The Complete AI Agents & MCP Course* by **Emmanuel Corels** (**Emmanuel Corels Academy**).

## What You Build
- `naive_release.py` — Failure-first baseline shipping `v2.4.0-rc1` straight to 100% traffic (reproduces prompt-injection `drop_audit_logs`, 96.0% -> 72.0% eval regression with 4,820ms p95, and 14.8% 5xx outage)
- `security_audit.py` — Gate 1: 6 automated red-team security probes
- `eval_gate.py` — Gate 2: 10-case golden P1/P2/P3 incident benchmark (`>= 95%` accuracy, `<= 1,500ms` p95, `<= 6,000` avg tokens)
- `canary_launcher.py` — Gate 3: Progressive `10% -> 50% -> 100%` canary rollout, automated instant rollback drill (180ms), and 64-char SHA-256 signed Release Certificate
- `mcp_launch_server.py` — FastMCP Release Server exposing 4 release-gate tools
- `workbench_server.py` — Live OpsMesh Production Launch Control Center GUI on `http://127.0.0.1:8060`
- `tests/test_launchgate.py` — 16 automated `pytest` checks

## Quick Start
```bash
python3 naive_release.py
python3 run_launchgate.py
pytest -v tests/test_launchgate.py
python3 workbench_server.py   # Open http://127.0.0.1:8060
```
