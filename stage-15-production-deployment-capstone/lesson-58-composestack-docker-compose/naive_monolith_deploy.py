#!/usr/bin/env python3
"""Failure-First Demo: Four real containerization mistakes that crash naive AI agent stacks."""
import re
import time


NAIVE_DOCKERFILE = """FROM python:3.12
ENV OPENAI_API_KEY=sk-live-9f8a7b6c5d4e3f2a1b0c
WORKDIR /app
COPY . .
USER root
CMD ["python3", "monolith_agent.py"]
"""

NAIVE_COMPOSE = {
    "services": {
        "vector-db": {"image": "qdrant/qdrant:latest", "ports": ["6333:6333"]},
        "agent-api": {
            "build": ".",
            "ports": ["8058:8058"],
            "depends_on": ["vector-db"],  # NO service_healthy condition!
        },
    }
}


def run_failure_demo() -> None:
    print("=" * 72)
    print("  NAIVE MONOLITH CONTAINER DEPLOYMENT — FAILURE-FIRST AUDIT")
    print("=" * 72)

    # Failure 1: Hardcoded secret baked into Dockerfile image layer
    print("\n[FAILURE 1] Hardcoded Secret Baked into Dockerfile Layer")
    secret_match = re.search(r"ENV\s+([A-Z0-9_]+)=(sk-[A-Za-z0-9-]+)", NAIVE_DOCKERFILE)
    if secret_match:
        print(f"  LEAKED IN IMAGE HISTORY: {secret_match.group(1)}={secret_match.group(2)}")
        print("  Impact: Anyone with registry pull access extracts the live API key.")

    # Failure 2: Root container & exposed internal Vector DB port
    print("\n[FAILURE 2] Root Container (UID 0) + Publicly Exposed Vector DB")
    print("  Dockerfile runs as: USER root (UID 0, writable root filesystem)")
    print("  vector-db publishes: 0.0.0.0:6333 -> direct internet access to embeddings!")

    # Failure 3: Missing healthcheck -> startup race condition crash
    print("\n[FAILURE 3] Missing Healthcheck -> Startup Race Condition Crash")
    api_boot_s = 0.12
    vdb_ready_s = 1.80
    print(f"  agent-api booted in {api_boot_s:.2f}s | vector-db HNSW warm-up needs {vdb_ready_s:.2f}s")
    print("  depends_on: ['vector-db'] only waits for container start, NOT readiness!")
    print("  ERROR: ConnectionRefusedError: [Errno 111] vector-db:6333 refused connection")
    print("  Container state: agent-api -> Restarting (CrashLoopBackOff, exit code 1)")

    # Failure 4: Single-process queue blocking inside HTTP worker
    print("\n[FAILURE 4] Single-Process Queue Blocking Inside HTTP Worker")
    job_duration_s = 18.6
    concurrent_users = 14
    print(f"  Ingestion job runs synchronously inside agent-api: {job_duration_s:.1f}s blocked")
    print(f"  {concurrent_users} concurrent /chat requests queued behind it -> HTTP 503/504 Timeouts")

    print("\n" + "=" * 72)
    print("  VERDICT: 4/4 CRITICAL DEPLOYMENT FAILURES — DO NOT SHIP THIS STACK")
    print("=" * 72)


if __name__ == "__main__":
    run_failure_demo()
