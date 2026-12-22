# Lesson 18: Persistent Agent Memory — Short-Term Session State + Long-Term SQLite & Semantic Memory

**Stage 5, Lesson 2** of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels Academy**.

## What You Build
A 100% local, deterministic, zero-API-key **3-Tier Persistent Agent Memory Engine**:
1. **Tier 1 — Short-Term Session State (`sessions`, `session_turns` in SQLite):** Persists active conversation turns per `session_id` and `user_id` across process restarts.
2. **Tier 2 — Long-Term Typed Memory (`memories`, `memory_audit` in SQLite):** Stores `fact`, `preference`, `episode`, and `policy` records with importance, confidence, access counts, TTL expiration, conflict/supersede upsert, soft-forget, and full audit logging.
3. **Tier 3 — Local Semantic + Hybrid Recall (`src/semantic_index.py`):** Deterministic TF-IDF + n-gram + concept cosine similarity combined with hybrid ranking (`0.60 * semantic + 0.25 * importance + 0.15 * recency`) and strict user isolation.
4. **Agent Memory Studio Web UI (`ui/memory_studio.py`):** Interactive dark-mode FastAPI studio at `http://127.0.0.1:8018` for live semantic search, SQLite inspection, memory upsert/supersede, and forget controls.

## Quick Start
```bash
uv sync
uv run python -m src.memory_demo
uv run python -m src.memory_demo --search "database stack and deployment target for billing"
uv run pytest -v
uv run uvicorn ui.memory_studio:app --host 127.0.0.1 --port 8018
```
