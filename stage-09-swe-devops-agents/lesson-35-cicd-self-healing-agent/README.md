# Lesson 35 — PipeHealer: Autonomous CI/CD Pipeline Diagnostics & Self-Healing Build Agent with MCP

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)
**Stage 9:** Industry Track 1 — Software Engineering, Coding & DevOps/SRE Agents

## What You Build
- **Broken CI/CD Pipeline Workspace (pipeline_repo/):** Realistic Python billing service with 3 deterministic CI failures (DEPENDENCY_CONFLICT, MISSING_CI_ENV, TIMEOUT_MISCONFIG) in Build #408.
- **4-Tool MCP CI/CD Server (mcp_cicd_server.py):** Exposes inspect_failed_job, propose_pipeline_fix, apply_and_rerun_pipeline, and record_incident_postmortem over MCP stdio with strict path confinement, file allowlisting, and atomic .snapshots/ rollback backups.
- **Autonomous Self-Healing Agent (pipe_healer_agent.py):** Connects over MCP stdio, diagnoses Build #408, applies bounded patches, re-runs all 3 local CI stages to Build #409 GREEN, and writes JSON + Markdown incident postmortems.
- **Live FastAPI Control Room (cicd_dashboard.py on port 8035):** Real-time dark-theme CI/CD dashboard with stage cards, root-cause log inspector, atomic rollback viewer, and MCP tool trace.

## Quick Start
uv sync
uv run python pipe_healer_agent.py
uv run pytest -v tests/test_pipe_healer.py
uv run uvicorn cicd_dashboard:app --host 127.0.0.1 --port 8035
