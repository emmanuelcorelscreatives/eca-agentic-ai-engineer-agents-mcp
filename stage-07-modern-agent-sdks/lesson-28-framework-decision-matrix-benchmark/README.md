# Lesson 28 — Framework Decision Matrix: Pure Python vs. LangGraph vs. OpenAI Agents SDK vs. CrewAI (Live Benchmark)

**Stage 7 Finale** of *Agentic AI Engineer: The Complete AI Agents & MCP Course* by **Emmanuel Corels Academy**.

## What You Build
A 100% deterministic, locally runnable **4-Stack Live Benchmark Harness** and **Architecture Decision Matrix Studio** comparing:
1. **Pure Python** (`httpx` + Pydantic tool loop, zero framework abstractions)
2. **LangGraph** (real `StateGraph` with typed state & conditional edges)
3. **OpenAI Agents SDK** (real `Agent` + `Runner` + `@function_tool` + `@input_guardrail`)
4. **CrewAI** (real `Agent` + `Task` + `Crew` with `output_pydantic`)

All four stacks execute the exact same **Customer Incident & Refund Triage Pipeline** against an identical local OpenAI-compatible `/v1/chat/completions` benchmark gateway (`local_bench_gateway.py` on `:8028`) with controlled mock LLM latency.

## Quick Start
```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e .

# 1. Start the local benchmark gateway & Decision Matrix Studio UI on :8028
.venv/bin/python local_bench_gateway.py

# 2. In another terminal, run the 4-stack live benchmark (5 runs per stack)
.venv/bin/python run_benchmark.py --runs 5 --incident INC-4028

# 3. Open the Studio UI in your browser
# http://127.0.0.1:8028

# 4. Run the automated pytest verification suite
.venv/bin/pytest -v
```
