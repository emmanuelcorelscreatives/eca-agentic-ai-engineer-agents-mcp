# Lesson 40 (Stage 10 Finale): PlaybookForge — Automated SOC Playbook & Executive Incident Report MCP Agent

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — **Emmanuel Corels Academy**

## What You Build
- **Failure-First Demo (`naive_report_gen.py`):** Shows why a single-pass LLM incident brief hallucinates IOCs, omits GDPR/SEC regulatory clocks, and auto-executes destructive containment actions.
- **4-Tool FastMCP Server (`mcp_playbook_server.py`):** Implements `load_incident_evidence`, `draft_soc_playbook_and_brief`, `evaluate_report_against_rubric`, and `stage_approved_incident_package`.
- **Evaluator-Optimizer Loop (`playbook_forge_agent.py`):** Iterates with a strict `max_iterations=3` safety cap, lifting v1 (**58/100 FAIL**) to v2 (**96/100 PASS**) with 100% evidence grounding and Blast-Radius Human Approval Gates.
- **Live SOC Workbench (`playbook_forge_workbench.py`):** FastAPI dashboard on port `8040` displaying iteration diffs, CISO executive brief preview, regulatory SLA clocks, interactive approval buttons, and MCP audit log.

## Quickstart
```bash
uv sync
uv run python naive_report_gen.py
uv run python playbook_forge_agent.py
uv run pytest -v
uv run uvicorn playbook_forge_workbench:app --host 127.0.0.1 --port 8040
```
