# Lesson 17 — Context Engineering & Token Budgeting: Stopping Context Rot with Sliding Windows & Compaction

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course (Emmanuel Corels Academy)
**Stage 5:** Context Engineering, Memory & Agentic RAG (Stage 5 Kickoff)

## What You Will Build
A 100% local, zero-API-key **Context Engineering & Token Budget Engine** using real `tiktoken` (`cl100k_base`) token counting:

1. **Explicit 5-Zone Token Budget Allocator (`src/budget.py`)** — partitions a `4,096`-token budget into System/Policy (15%), Tool Schemas (15%), Rolling Summary / Compacted Memory (20%), Active Sliding Window (35%), and Output Generation Headroom (15%).
2. **Three Context Management Strategies (`src/strategies.py`)** — compares *Unmanaged Context*, *Naive Truncation*, *Tool-Pair-Safe Sliding Window*, and *Structured Context Compaction*.
3. **24-Turn Context Rot Benchmark (`src/context_rot_demo.py`)** — reproduces real context overflow, orphaned tool results, lost constraints, and measures exact token savings & cost reduction.
4. **Interactive Token Budget Studio (`ui/context_budget_studio.py`)** — dark-themed web UI on `http://127.0.0.1:8017` with a live 5-zone stacked budget bar, strategy switcher, cost comparison, and turn-by-turn eviction/compaction inspector.

## Quickstart
```bash
uv sync
uv run python -m src.context_rot_demo
uv run python -m src.context_rot_demo --inspect-compaction
uv run pytest -v
uv run uvicorn ui.context_budget_studio:app --host 127.0.0.1 --port 8017
```
