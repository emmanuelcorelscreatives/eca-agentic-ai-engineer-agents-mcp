#!/usr/bin/env bash
# Lesson 3: Local & Cloud Model Backends - Emmanuel Corels Academy
# Agentic AI Engineer: The Complete AI Agents & MCP Course

# 1. Install Ollama from scratch (Linux)
curl -fsSL https://ollama.com/install.sh | sh
ollama --version

# 2. Start the local Ollama server (listens on port 11434)
ollama serve

# 3. Pull and inspect a compact local model (new terminal)
ollama pull qwen2.5:0.5b
ollama list
ollama show qwen2.5:0.5b

# 4. Test the OpenAI-compatible endpoint with curl
curl -s http://localhost:11434/v1/chat/completions   -H "Content-Type: application/json"   -d '{"model":"qwen2.5:0.5b","messages":[{"role":"user","content":"Say hello in 5 words."}],"temperature":0}'

# 5. Set up the Python project and secret hygiene
cp .env.example .env
# Edit .env and paste your real XAI_API_KEY (never commit .env)
uv sync
uv run python check_env.py

# 6. Call local Ollama with the OpenAI Python SDK
uv run python test_local_ollama.py

# 7. Run the unified local + cloud hybrid model router
uv run python model_router.py
