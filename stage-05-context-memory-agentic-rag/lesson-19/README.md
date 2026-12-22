# Lesson 19: Classic RAG vs. Agentic RAG — Local Hybrid Search Engine (BM25 + Embeddings)

Part of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels Academy**.

## What You Build
- **14-Document Engineering Knowledge Base (`data/docs/`)**: Runbooks, MCP error specs (`ERR_POOL_4092`, `MCP-E-301`), deployment policies, and architecture guides.
- **Pure-Python BM25 Lexical Index (`src/bm25_index.py`)**: Exact keyword and error-code search with `k1=1.5` and `b=0.75`.
- **Deterministic Local Vector Index (`src/vector_index.py`)**: 32-dim L2-normalized semantic embeddings with cosine similarity (zero external API keys).
- **Reciprocal Rank Fusion (RRF) & Agentic RAG Loop (`src/hybrid_rag.py`)**: Fuses BM25 + Vector ranks (`k=60`) and upgrades single-shot RAG into a self-routing **Plan -> Retrieve -> Grade -> Rewrite -> Re-Retrieve -> Synthesize** loop.
- **Interactive Hybrid & Agentic RAG Studio UI (`ui/rag_studio.py`)**: Dark-mode FastAPI web studio on `http://127.0.0.1:8019`.

## Quick Start
```bash
uv sync
uv run python -m src.rag_demo --compare
uv run python -m src.rag_demo --agentic "How do we fix ERR_POOL_4092 and what is our canary rollback threshold if the patch spikes 5xx errors?"
uv run pytest -v
uv run uvicorn ui.rag_studio:app --host 127.0.0.1 --port 8019
```
