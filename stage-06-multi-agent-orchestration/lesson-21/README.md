# Lesson 21: Core Multi-Agent Patterns

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — **Emmanuel Corels Academy**
**Stage 6 Kickoff:** Multi-Agent Patterns & Stateful Orchestration

Build and benchmark the four foundational production multi-agent topologies—100% locally and deterministically with zero external API keys:

1. **Intent Router (`src/router_pattern.py`):** Confidence-scored intent routing (`security`, `billing`, `devops`) with threshold-based fallback escalation to `GeneralTriageAgent`.
2. **Async Parallel Fan-Out / Gather (`src/fanout_pattern.py`):** Concurrent specialist execution via `asyncio.gather` benchmarked directly against sequential execution.
3. **Dynamic Orchestrator-Worker (`src/orchestrator_worker.py`):** Runtime task decomposition into typed specialist subtasks, parallel worker dispatch, and attributed synthesis.
4. **Evaluator-Optimizer Loop (`src/evaluator_optimizer.py`):** Multi-criteria rubric scoring (Completeness, Metrics Accuracy, Action Items, Tone — pass threshold `>= 0.90`) with targeted critique and a hard `max_iterations` safety cap.
5. **Multi-Agent Patterns Studio (`ui/patterns_studio.py`):** Interactive FastAPI dark-mode web UI on `http://127.0.0.1:8021`.

## Quickstart

```bash
uv sync
uv run python -m src.patterns_demo
uv run pytest -v
```

## Launch the Interactive Studio UI

```bash
uv run uvicorn ui.patterns_studio:app --host 127.0.0.1 --port 8021
```

Open `http://127.0.0.1:8021` in your browser to explore all four patterns interactively.
