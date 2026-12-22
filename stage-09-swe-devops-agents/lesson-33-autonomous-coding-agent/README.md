# Lesson 33 — Autonomous Terminal Coding Agent: Codebase Search, Patch Diffs & Test-Driven Self-Repair

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Stage 9:** Industry Track 1 — Software Engineering, Coding & DevOps/SRE Agents  
**Instructor:** Emmanuel Corels · Emmanuel Corels Academy ([www.emmanuelcorels.com](https://www.emmanuelcorels.com))

## What You Build (CodeMedic)
- **`target_repo/`**: Python billing & sliding-window rate-limiter microservice (`rate_limiter.py`, `billing.py`, `test_suite.py`) with 2 realistic production bugs (`4 passed, 2 failed` baseline).
- **`mcp_code_server.py`**: 4-tool MCP Codebase & Self-Repair Server over stdio (`search_codebase`, `read_file_lines`, `apply_unified_diff`, `run_pytest_suite`) with workspace path confinement (`resolve_safe_path`) and atomic rollback snapshots.
- **`coding_agent.py`**: Bounded Test-Driven Self-Repair loop over MCP stdio (`4/6` -> `5/6` -> `6/6` green) with regression rollback, JSONL trace logging (`repair_trace.jsonl`), and path-traversal guardrail audit (`../../etc/passwd` -> `PATH_CONFINEMENT_DENIED`).
- **`workbench_gui.py`**: FastAPI Live Coding Agent Workbench & Diff Inspector on port `8033` with Reset Bugs / Run Self-Repair Loop controls, color-coded unified diff tabs, Before/After pytest verification, and Security Guardrail Audit Log.
- **`tests/test_coding_agent.py`**: 8-test automated pytest verification suite (`8/8` passing).

## Quickstart
```bash
uv sync
uv run python reset_bugs.py
PYTHONPATH=target_repo uv run pytest target_repo/test_suite.py -v --tb=short
uv run python coding_agent.py
uv run pytest tests/test_coding_agent.py -v
```

## Launch Live Workbench GUI (Port 8033)
```bash
uv run uvicorn workbench_gui:app --host 127.0.0.1 --port 8033
```
Open `http://127.0.0.1:8033` in your browser.
