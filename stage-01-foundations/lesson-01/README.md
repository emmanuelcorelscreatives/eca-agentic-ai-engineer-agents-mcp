# Lesson 1 — Workflows vs. Autonomous AI Agents (Live Python Lab)

Course: **Agentic AI Engineer: The Complete AI Agents & MCP Course**
Instructor: **Emmanuel Corels** — Emmanuel Corels Academy

## What Is Included
- `orders.json` — Sample customer order & expedited reship policy dataset (ORD-1041 through ORD-1044).
- `deterministic_workflow.py` — Rule-based hardcoded Python lookup script (succeeds on exact `ORD-1042`, fails with `KeyError` on natural language).
- `autonomous_agent.py` — Pure-Python tool-calling agent loop (Reason -> Act -> Observe) using standard library `urllib.request` and any OpenAI-compatible API endpoint.
- `commands.md` — Exact terminal commands demonstrated in Lesson 1.

## Quick Start
1. Export your API key (never hardcode secrets in source files):
   ```bash
   export XAI_API_KEY="your-api-key-here"
   ```
2. Run the deterministic workflow happy path:
   ```bash
   python3 deterministic_workflow.py "ORD-1042"
   ```
3. Watch the deterministic workflow fail on messy natural language:
   ```bash
   python3 deterministic_workflow.py "Hey, my ergonomic keyboard order is late and I am moving tomorrow. Can you check its status and tell me if I qualify for an expedited reship?"
   ```
4. Run the autonomous Python agent on that exact same message:
   ```bash
   python3 autonomous_agent.py "Hey, my ergonomic keyboard order is late and I am moving tomorrow. Can you check its status and tell me if I qualify for an expedited reship?"
   ```
