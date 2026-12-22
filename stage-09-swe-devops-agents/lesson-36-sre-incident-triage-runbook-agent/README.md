# Lesson 36 (Stage 9 Finale) — OnCallPilot: SRE Incident Triage, Log Root-Cause & Runbook Execution Agent with MCP

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)
**Stage 9:** Industry Track 1 — Software Engineering, Coding & DevOps/SRE Agents

## What You Build
- **Deterministic SEV-1 Incident Workspace (incident_env/):** Incident INC-9042 on checkout-api after deploy v2.14.3 — p99 latency 4820ms, HTTP 503 error rate 34.8%, DB pool saturated at 20/20 with 16 leaked idle transactions. Includes service metrics, structured checkout-api and db-pool JSONL logs, a tiered runbook catalog, an audit trail, and postmortem reports.
- **4-Tool MCP SRE Server (mcp_sre_server.py):** Exposes correlate_incident_telemetry, select_approved_runbook, execute_runbook_step, and publish_incident_timeline over MCP stdio. A tiered policy gate auto-approves safe, idempotent runbooks (RB-01, RB-02) and blocks the destructive RB-99 (drop stale tables) behind HUMAN_APPROVAL_REQUIRED at both selection and execution time.
- **Autonomous OnCallPilot Agent (oncall_pilot_agent.py):** Launches the MCP server over stdio, discovers all four SRE tools, and runs a 5-step loop: correlate telemetry, probe the RB-99 guardrail, select RB-01, execute remediation, and publish the incident timeline.
- **Live FastAPI SRE Incident Command Center (sre_command_center.py on port 8036):** KPI cards, correlated root-cause logs, runbook policy guardrail matrix, live MCP tool audit trail, and executive postmortem, with one-click Autonomous Triage and Remediate.
- **8-Test Pytest Suite (tests/test_oncall_pilot.py):** Verifies root-cause correlation, RB-01 selection, RB-99 blocking, SLO recovery, idempotency, audit trail, and timeline generation.

## Quick Start
uv sync
uv run python -c "from mcp_sre_server import reset_incident_env; reset_incident_env()"
cat incident_env/metrics/service_metrics.json
cat incident_env/logs/checkout_api.jsonl
cat incident_env/logs/db_pool.jsonl
cat incident_env/runbooks/catalog.json
nl -ba mcp_sre_server.py | sed -n '149,174p'
nl -ba oncall_pilot_agent.py | sed -n '20,56p'
uv run python oncall_pilot_agent.py --reset
cat incident_env/reports/incident_INC-9042_timeline.md
uv run uvicorn sre_command_center:app --host 127.0.0.1 --port 8036
uv run pytest -v
