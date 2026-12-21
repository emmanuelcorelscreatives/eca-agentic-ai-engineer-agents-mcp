# Lesson 3 Command Reference

## 1. Install Ollama From Scratch (Linux)
```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama --version
ollama serve &
```

## 2. Pull and Test a Compact Local Model
```bash
ollama pull qwen2.5:0.5b
ollama list
curl -s http://localhost:11434/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen2.5:0.5b","messages":[{"role":"user","content":"Say hello in 5 words."}],"temperature":0}'
```

## 3. Set Up Python Environment & Secret Hygiene
```bash
uv sync
uv run python check_env.py
```

## 4. Test Local Ollama via OpenAI Python SDK
```bash
uv run python test_local_ollama.py
```

## 5. Run the Unified Local + Cloud Hybrid Model Router
```bash
uv run python model_router.py
```
