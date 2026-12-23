# Lesson 47 — DeskPilot: Enterprise IT Helpdesk & Ticketing MCP Agent

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course (Stage 12, Lesson 47 of 60)  
**Instructor:** Emmanuel Corels · Emmanuel Corels Academy  
**Stack:** Python 3.11+ · FastMCP · FastAPI · Uvicorn · Pytest (Port `8047`)

## What You Build
**DeskPilot** is a deterministic, audit-ready Enterprise IT Helpdesk & Ticketing MCP Agent featuring 4 FastMCP tools:
1. `search_verified_kb` — Searches the versioned IT Knowledge Base (`it_kb.json`, `KB-101`–`KB-106`) with SHA-256 integrity verification and refuses to hallucinate unverified commands.
2. `run_readonly_diagnostics` — Runs 5 safe, read-only endpoint probes (`vpn_cert_status`, `dns_resolution`, `sso_lockout_state`, `mfa_push_anomalies`, `disk_quota`) with zero side effects.
3. `classify_and_route_escalation` — Deterministically routes tickets across `TIER_1_GUIDED_RESOLUTION` (4h SLA), `P1_SECOPS_ESCALATION` (15m SLA), and `TIER_2_IAM_APPROVAL_GATE` (2h SLA).
4. `enforce_ticket_action_gate` — Blocks unsafe auto-closes and unapproved Domain Admin grants, emitting a deterministic SHA-256 ticket audit receipt.

## Quick Start
```bash
uv sync
# 1. Failure-First Demo (see 3 critical violations from an ungrounded bot)
uv run python naive_helpdesk_bot.py

# 2. Run the 4-Tool DeskPilot MCP Pipeline
uv run python run_deskpilot_pipeline.py

# 3. Launch the Interactive Web Workbench (http://127.0.0.1:8047)
uv run uvicorn deskpilot_workbench:app --host 127.0.0.1 --port 8047

# 4. Run the Automated 10-Test Pytest Suite
uv run pytest -v
```
