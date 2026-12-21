# Lesson 4: LLM Mechanics for Agents — System Prompts, Tokens & Structured JSON Outputs

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)

## Included Files
- `pyproject.toml` — uv project manifest (`openai`, `pydantic`, `python-dotenv`, `tiktoken`)
- `.env.example` — Safe environment template (copy to `.env` and add your API key)
- `.gitignore` — Protects `.env`, `.venv/`, and Python cache files from being committed
- `token_budget.py` — Subword tokenization comparison (`cl100k_base` vs. `o200k_base`) and live `ContextBudgetTracker`
- `system_prompt_contract.py` — Side-by-side comparison of an unprotected user-only prompt vs. a 4-part System-Prompt Contract under prompt injection
- `structured_outputs.py` — Pydantic v2 `AgentTriageResult` schema generation, strict API `response_format` JSON Schema enforcement, and `ValidationError` guard
- `commands.sh` — Exact commands executed in Lesson 4

## Quick Start
```bash
cp .env.example .env
# Edit .env and set your XAI_API_KEY (never commit .env)
uv sync
uv run python token_budget.py
uv run python system_prompt_contract.py
uv run python structured_outputs.py
```

Website: https://www.emmanuelcorels.com
