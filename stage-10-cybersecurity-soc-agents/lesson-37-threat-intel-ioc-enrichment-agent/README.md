# Lesson 37: Threat-Intelligence & IOC Enrichment MCP Server + Automated SOC Triage Agent (ThreatPulse)

Part of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels** (Emmanuel Corels Academy).

## Quick Start
```bash
uv sync
uv run python -c "from mcp_threat_intel_server import reset_soc_env; print(reset_soc_env())"
uv run python naive_triage.py
uv run python threat_pulse_agent.py --reset
uv run uvicorn soc_triage_workbench:app --host 127.0.0.1 --port 8037
uv run pytest tests/ -v
```

## Mini-Challenge & Cheat Sheet
- Practice the starter exercise in `challenge/` (`uv run pytest challenge/test_challenge.py -v`) and verify against `solution/` (`uv run pytest solution/test_solution.py -v`).
- Review the included 1-page PDF cheat sheet: `lesson-37-cheatsheet.pdf`.
