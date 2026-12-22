# Lesson 26 — Anthropic / Claude Agent Patterns: Tool Use, Subagent Delegation & Computer-Use Workflows

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — **Emmanuel Corels Academy** (Stage 7, Lesson 2)

## What You Build in This Lab
1. **Local Anthropic Messages API Gateway (`local_claude_gateway.py`)** — FastAPI server on `http://127.0.0.1:8026` implementing `POST /v1/messages` with authentic Anthropic response schemas (`stop_reason: "tool_use"` / `"end_turn"`, `tool_use` & `tool_result` blocks, token usage, and `computer_20250124` actions) plus an interactive **Claude Agent & Computer-Use Workbench** web UI.
2. **Pattern 1 — Structured `tool_use` / `tool_result` Loop (`agent_patterns.py`)** — Real `anthropic.Anthropic` client handling typed JSON tool calls and `stop_reason` state transitions.
3. **Pattern 2 — Subagent Delegation with Isolated Context Windows** — Orchestrator delegates specialized work to a **Code-Audit Subagent** and a **Computer-Use Subagent**, each starting with a clean `messages=[]` window and returning only compact structured summaries so parent context never bloats.
4. **Pattern 3 — Sandboxed Computer-Use with `SafetyPolicyGate`** — Perception-action loop (`screenshot` -> coordinate-validated `left_click` / `type`) with a deterministic policy gate that blocks `submit_payment` and `delete_database` pending explicit human approval.

## Quick Start (100% Local, Zero API Keys Needed)
```bash
uv venv .venv
source .venv/bin/activate
uv pip install anthropic fastapi uvicorn httpx pytest

# Terminal 1: Start the Local Claude Gateway + Web Workbench
uvicorn local_claude_gateway:app --host 127.0.0.1 --port 8026

# Terminal 2: Run the CLI patterns
python demo.py --pattern tool_use
python demo.py --pattern subagents
python demo.py --pattern computer_use

# Run the automated test suite
pytest -v tests/test_claude_patterns.py
```

Open `http://127.0.0.1:8026` in your browser to use the interactive **Claude Agent & Computer-Use Workbench**.

## Switching to Live Anthropic Claude in Production
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
python demo.py --pattern tool_use --live
```

---
© Emmanuel Corels Academy · [www.emmanuelcorels.com](https://www.emmanuelcorels.com)
