# Lesson 27: Role-Based Multi-Agent Collaboration with CrewAI & Structured Task Pipelines

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — **Emmanuel Corels Academy**

## What You Will Build
A 3-agent **Release Readiness Crew** powered by the real `crewai` Python SDK that runs **100% deterministically and locally** without paid API keys (and swaps seamlessly to live OpenAI, Anthropic, or Ollama models):

1. **Role-Based Agents + Custom `BaseTool`s**:
   - **Release Intelligence Analyst** (`service_telemetry_lookup`)
   - **Security & Compliance Reviewer** (`security_policy_audit`)
   - **Executive Briefing Writer** (synthesizes upstream evidence)
2. **Structured Task Pipelines (`context=[...]` + `output_pydantic=...`)**:
   - Task 1 -> `ReleaseFindings`
   - Task 2 (`context=[telemetry_task]`) -> `SecurityVerdict`
   - Task 3 (`context=[telemetry_task, security_task]`) -> `GoNoGoBrief`
3. **`Process.sequential` vs. `Process.hierarchical`**:
   - Compare deterministic linear handoffs against Manager-delegated orchestration (`manager_llm`).
4. **CrewAI Mission Control & Task Pipeline Dashboard**:
   - Live FastAPI web UI on `http://127.0.0.1:8027` showing the crew roster, task DAG, Pydantic JSON artifacts, latency comparison, and execution audit log.

## Quick Start
```bash
uv venv .venv --python 3.12
source .venv/bin/activate
uv pip install crewai fastapi uvicorn pytest

# Terminal 1: Start the local OpenAI-compatible gateway + Mission Control UI
uvicorn local_crew_gateway:app --host 127.0.0.1 --port 8027

# Terminal 2: Run CLI demos
export OPENAI_API_BASE=http://127.0.0.1:8027/v1
export OPENAI_API_KEY=local-demo-key

python demo.py --mode sequential --release REL-2026-042
python demo.py --mode sequential --release REL-2026-043
python demo.py --mode compare --release REL-2026-042

# Run the automated test suite
pytest -v
```

## Switching to Live OpenAI or Ollama
Simply point `OPENAI_API_BASE`, `OPENAI_API_KEY`, and `CREW_MODEL` at your live provider:
```bash
export OPENAI_API_BASE=https://api.openai.com/v1
export OPENAI_API_KEY="your-key-here"
export CREW_MODEL="openai/gpt-4o-mini"
python demo.py --mode sequential
```
