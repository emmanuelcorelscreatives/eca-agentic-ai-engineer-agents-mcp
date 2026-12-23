# Stage 15, Lesson 58 — ComposeStack: Containerizing the Full AI Agent Stack (Port 8058)

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course  
**Instructor:** Emmanuel Corels  
**Project:** ComposeStack (Docker Compose + Multi-MCP Servers + Vector DB + Async Worker Queue)

## What You Build
- **Production Container Artifacts:** Multi-stage `Dockerfile.api`, `Dockerfile.mcp`, `Dockerfile.worker`, `.env.example`, and `docker-compose.yml` defining **5 isolated services** (`vector-db`, `mcp-search`, `mcp-ops`, `worker-queue`, `agent-api`).
- **Hardened Security & Reliability:** Non-root UIDs (`10001`–`10004`), `read_only: true` rootfs with `tmpfs: [/tmp]`, `depends_on: condition: service_healthy`, internal `agent-net` (`internal: true`) vs `edge-net`, explicit `mem_limit` & `cpus`, and named volumes (`vector_data`, `queue_data`).
- **Offline Multi-Service Runtime & 4 FastMCP Tools:** `validate_compose_topology`, `dispatch_async_job`, `query_vector_index`, and `export_stack_health_receipt`.
- **Live Operations Workbench GUI (Port 8058):** Interactive FastAPI dashboard for topology auditing, dependency-wave boot, Vector DB cosine retrieval, async worker queue + Dead-Letter Queue (DLQ) testing, and SHA-256 health receipt verification.

## Quickstart
```bash
python3 naive_monolith_deploy.py      # Failure-First Demo (4 real container mistakes)
python3 composestack_demo.py          # End-to-End ComposeStack CLI Pipeline
python3 composestack_workbench.py     # Launch Live Operations Workbench on http://127.0.0.1:8058
pytest -v test_composestack.py        # Run 12/12 automated verification tests
```
