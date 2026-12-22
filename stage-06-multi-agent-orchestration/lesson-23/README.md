# Lesson 23: Stateful Agent Graphs with LangGraph

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — **Emmanuel Corels Academy**

Build a production-grade, 100% local and deterministic **LangGraph StateGraph** with:
- **Typed State Reducers** (Annotated[list[str], operator.add]) so nodes append to evidence and audit_log without overwriting history.
- **Conditional Cycles** (route_after_diagnosis) that loop into deep_probe when confidence is below 0.85 and escalate safely if max_attempts is exhausted.
- **SQLite Checkpointing & Human-in-the-Loop Pause/Resume** (SqliteSaver + interrupt_before=["execute_remediation"]) surviving full process restarts.
- **Time-Travel & Checkpoint Forking** (get_state_history + update_state(..., checkpoint_id=...)) to compare safe_rollback vs. canary_patch without losing prior history.
- **Interactive LangGraph State & Checkpoint Studio** (FastAPI Web UI on http://127.0.0.1:8023).

## Quick Start

    uv sync
    uv run python -m src.graph_demo
    uv run python -m src.graph_demo --time-travel
    uv run pytest -v
    uv run uvicorn ui.graph_studio:app --host 127.0.0.1 --port 8023
