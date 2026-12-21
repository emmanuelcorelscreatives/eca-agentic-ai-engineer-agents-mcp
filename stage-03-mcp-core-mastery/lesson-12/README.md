# Lesson 12 — Live Protocol Debugging & Testing with the Official MCP Inspector

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course (Stage 3, Lecture 4 — Stage 3 Finale)  
**Instructor:** Emmanuel Corels — Emmanuel Corels Academy (`www.emmanuelcorels.com`)

## Overview
This lab pairs a realistic Python **FastMCP** server (`incident_triage_server.py`, shipped with the intentional `KeyError: 'sev_level'` bug on line 65) with the official **MCP Inspector** (`@modelcontextprotocol/inspector`) so you can inspect live JSON-RPC protocol traffic, test Tools, Resources, Resource Templates, and Prompts interactively, catch a real server-side `isError: true` bug, fix it live, and verify the fix via both the Web UI and `--cli` regression mode.

## Files
- `incident_triage_server.py` — Production-style Incident Triage FastMCP server exposing 2 tools (`list_open_incidents`, `escalate_incident`), 1 static resource (`incident://status/summary`), 1 dynamic resource template (`incident://service/{service_name}/runbook`), and 1 prompt (`postmortem_draft`).
- `mcp_inspector.json` — Ready-to-use MCP Inspector server configuration (relative `cwd` of `.`, so run the Inspector from this lesson folder).
- `incident_triage_server_fixed.py` — Reference solution with line 65 corrected from `ticket["sev_level"]` to `ticket["severity"]`. Compare it with your own fix after debugging `incident_triage_server.py`.
- `pyproject.toml` & `uv.lock` — Reproducible Python environment pinned to `mcp<2`.
- `src/incident_triage_lab/__init__.py` — Small package module required by `pyproject.toml` so `uv sync` builds the project.

## Quickstart
```bash
uv sync

# 1. Launch the Official MCP Inspector Web UI
npx -y @modelcontextprotocol/inspector --config mcp_inspector.json

# 2. Run headless CLI protocol smoke tests
npx -y @modelcontextprotocol/inspector --cli \
  --config mcp_inspector.json \
  --server incident-triage-server \
  --method tools/list

npx -y @modelcontextprotocol/inspector --cli \
  --config mcp_inspector.json \
  --server incident-triage-server \
  --method tools/call \
  --tool-name escalate_incident \
  --tool-arg incident_id=INC-401 \
  --tool-arg priority=1 \
  --tool-arg oncall_team=sre-payments
```
