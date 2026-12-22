# Lesson 20: Self-Correcting Agentic RAG with Verified Citations (Reusable MCP Server)

**Stage 5 Finale — Agentic AI Engineer: The Complete AI Agents & MCP Course**
By **Emmanuel Corels — Emmanuel Corels Academy**

## What You Build
- **Exact Line-Numbered Knowledge Base (`src/knowledge_base.py`):** 8 production runbooks (16 chunks) with hybrid search (Okapi BM25 + 32-dim local semantic vectors + RRF k=60).
- **Claim-Level Citation Verifier (`src/citation_verifier.py`):** Audits every atomic claim for citation presence, existence, numeric/code exactness, and lexical grounding.
- **Self-Correcting Agentic RAG Engine (`src/self_correcting_rag.py`):** Detects unsupported/fabricated claims, rewrites targeted sub-queries, re-retrieves, re-verifies until 100% grounded, or cleanly abstains on off-corpus questions.
- **Reusable FastMCP Server (`src/rag_mcp_server.py`):** Exposes 3 MCP tools (`ask_verified_rag`, `search_knowledge_base`, `verify_answer_citations`) and 2 MCP resources (`rag://corpus/index`, `rag://doc/{doc_id}`) over STDIO.
- **Interactive RAG & MCP Inspector Studio (`ui/rag_mcp_studio.py`):** Dark-mode FastAPI web UI on `http://127.0.0.1:8020`.

## Quick Start
```bash
uv sync
uv run python -m src.mcp_client_demo
uv run pytest -v
uv run uvicorn ui.rag_mcp_studio:app --host 127.0.0.1 --port 8020
```
