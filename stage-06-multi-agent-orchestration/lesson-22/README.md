# Lesson 22: Building a Multi-Agent Team from Scratch (Planner, Researcher, Executor & Reviewer)

Part of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels Academy** (Stage 6, Lesson 2).

## What You Build
A 100% local, deterministic, framework-free 4-agent engineering team communicating through a typed Pydantic **Shared Blackboard & Message Bus**:

1. **PlannerAgent** (`src/agents.py`): Decomposes an engineering goal into ordered `TaskSpec` nodes (`T1 -> T2 -> T3`) with explicit dependencies and 5 SLA criteria.
2. **ResearcherAgent** (`src/agents.py`): Queries local engineering knowledge bases (`data/kb/`) and writes 5 cited `EvidenceCard`s (`EV-01` through `EV-05`) to the Blackboard.
3. **ExecutorAgent** (`src/agents.py`): Produces a concrete runbook, config snippet, and validation checklist, and repairs defects when the Reviewer sends structured `required_fixes`.
4. **ReviewerAgent** (`src/agents.py`): Audits every artifact against all 5 evidence cards, catches the stale timeout (`15000 ms` vs `2500 ms`) and missing rollback trigger on Revision 1 (`REJECTED`, score `0.60`), and signs off Revision 2 (`APPROVED`, score `1.00`).
5. **TeamOrchestrator** (`src/team_orchestrator.py`): Enforces `max_revisions` and `max_total_steps` guardrails so teams never loop infinitely.
6. **Mission Control Web UI** (`ui/team_studio.py`): Interactive FastAPI dashboard on `http://127.0.0.1:8022` showing all 4 agent swimlanes, the Blackboard message bus, and Revision 1 vs Revision 2 diff.

## Quickstart

```bash
uv sync
uv run python -m src.team_demo
uv run python -m src.team_demo --strict-cap 1
uv run pytest -v
uv run uvicorn ui.team_studio:app --host 127.0.0.1 --port 8022
```
