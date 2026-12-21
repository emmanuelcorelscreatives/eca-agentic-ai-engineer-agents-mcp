# Lesson 7: Multi-Tool Agents — Safely Wiring File, Shell, SQL & HTTP API Tools Together

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course
**Stage 2:** Building AI Agents from Scratch — No Frameworks
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)

## Included Files
- `pyproject.toml` — Minimal dependencies (`openai`, `python-dotenv`) managed with `uv`
- `setup_ops_db.py` — Creates local SQLite `ops_incidents.db` with 4 incident records
- `safe_tools.py` — 4 defense-in-depth tools (`read_workspace_file`, `run_safe_command`, `query_ops_db`, `fetch_service_health`) + JSONL audit logger
- `multi_tool_agent.py` — Pure-Python multi-tool agent powered by xAI Grok (`grok-4.20-0309-non-reasoning`) + `--test-guardrails` probe mode
- `safety_inspector_gui.py` — Local Mock Health API (`127.0.0.1:8768`) + Browser Safety & Audit Inspector GUI (`127.0.0.1:8767`)
- `sandbox_docs/payments_runbook.md` — Sandboxed SRE incident runbook
- `commands.sh` — Exact commands run in Lesson 7

## Quick Start
```bash
export XAI_API_KEY="YOUR_API_KEY_HERE"
uv sync
uv run python setup_ops_db.py
uv run python multi_tool_agent.py --test-guardrails
uv run python safety_inspector_gui.py   # keep running in terminal 1
uv run python multi_tool_agent.py       # run live agent in terminal 2
```
Open `http://127.0.0.1:8767` in your browser to inspect the live Safety & Audit Inspector GUI.
