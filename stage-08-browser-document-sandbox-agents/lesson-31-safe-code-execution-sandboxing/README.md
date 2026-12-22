# Stage 8, Lesson 31: Safe Code-Execution Sandboxing with Ephemeral Docker Containers

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Instructor:** Emmanuel Corels (Emmanuel Corels Academy)

## What You Build
- **Hardened Dockerfile.sandbox** (non-root UID 65532:65532, minimal Python 3.12-slim image, networking tools stripped).
- **sandbox_policy.py** — Pydantic v2 SandboxPolicy + hardened docker run builder (--rm --network=none --read-only --memory=128m --cpus=0.5 --pids-limit=64 --cap-drop=ALL --security-opt=no-new-privileges) and security validator that rejects --privileged and --network=host.
- **sandbox_runner.py** — Ephemeral execution engine that uses a local Docker daemon when available and automatically falls back to Linux kernel bubblewrap (bwrap --unshare-net --unshare-pid --ro-bind) + prlimit when running inside a container without a Docker socket, logging every run to audit_log.jsonl.
- **sandbox_mcp_server.py** — 4-tool MCP server over stdio (build_docker_policy, validate_sandbox_policy, execute_sandboxed_python, inspect_audit_log).
- **sandbox_inspector_app.py** — Live FastAPI Sandbox Execution & Security Inspector web UI on port 8031.
- **tests/test_sandbox_mcp.py** — 8 automated Pytest security & MCP integration tests.

## Quick Start
    uv sync
    uv run python run_sandbox_agent.py
    uv run uvicorn sandbox_inspector_app:app --host 127.0.0.1 --port 8031
    uv run pytest -v
