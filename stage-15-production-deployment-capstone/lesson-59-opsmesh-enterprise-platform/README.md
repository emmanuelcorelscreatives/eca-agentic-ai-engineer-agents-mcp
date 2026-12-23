# Lesson 59: Flagship Capstone Part 1 — OpsMesh Multi-Agent Enterprise Operations Platform

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course
**Instructor:** Emmanuel Corels | Emmanuel Corels Academy
**Stage 15, Lesson 59** | **Port:** 8059

## Architecture Overview

OpsMesh replaces an unsafe single monolithic agent with 4 coordinated specialist roles backed by 3 isolated FastMCP domain servers:

- **TriageAgent** (no MCP write access): deduplicates 47 cascading P1 alerts into 1 root incident with correlation trace_id.
- **DiagnosticsAgent** (mcp-telemetry read-only): queries cluster metrics, sanitized error log slices, and standby replica lag.
- **RunbookAgent** (mcp-runbooks read-only): matches SOP-DB-014, retrieves historical postmortems, estimates blast radius.
- **SupervisorGate** (mcp-remediation policy-gated write): stages dry-run diff, verifies HMAC-SHA256 supervisor approval token, emits SHA-256 audit receipt.

## Quickstart

```bash
pip install -r requirements.txt
python3 naive_monolith.py
python3 opsmesh_demo.py
python3 workbench_server.py
pytest -v tests/test_opsmesh.py
```
