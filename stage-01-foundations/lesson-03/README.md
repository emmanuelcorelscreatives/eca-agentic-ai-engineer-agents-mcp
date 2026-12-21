# Lesson 3: Local & Cloud Model Backends — Ollama From Scratch & OpenAI-Compatible APIs

Part of **Agentic AI Engineer: The Complete AI Agents & MCP Course** by **Emmanuel Corels Academy**.

## What You Will Build
1. A clean from-scratch **Ollama** installation running locally on port `11434` with `qwen2.5:0.5b`.
2. Production-grade `.env` secret hygiene using `python-dotenv`, `.env.example`, and `.gitignore` (never committing or printing real API keys).
3. A unified **Hybrid Model Router** (`model_router.py`) using a single OpenAI-compatible Python interface that switches seamlessly between `$0` private local models (`http://localhost:11434/v1`) and frontier cloud models (`https://api.x.ai/v1`).

## Quick Start
```bash
cp .env.example .env
# Edit .env and add your real XAI_API_KEY (or any OpenAI-compatible provider key)
uv sync
uv run python check_env.py
uv run python test_local_ollama.py
uv run python model_router.py
```
