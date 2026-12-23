#!/usr/bin/env python3
"""ComposeStack FastMCP Server — 4 production container operations tools."""
from __future__ import annotations

from typing import Any
from fastmcp import FastMCP

from composestack_core import ComposeStackRuntime

mcp = FastMCP("ComposeStackOps")
_RUNTIME = ComposeStackRuntime()
_RUNTIME.boot_stack()


def get_runtime() -> ComposeStackRuntime:
    return _RUNTIME


@mcp.tool()
def validate_compose_topology() -> dict[str, Any]:
    """Audit docker-compose.yml and Dockerfile.* across all 6 production security & health gates."""
    return _RUNTIME.validator.validate()


@mcp.tool()
def dispatch_async_job(job_id: str, job_type: str, doc_count: int = 12, simulate_failures: int = 0) -> dict[str, Any]:
    """Dispatch a non-blocking background job to worker-queue with retry and dead-letter queue isolation."""
    return _RUNTIME.worker_queue.dispatch(
        job_id=job_id,
        job_type=job_type,
        payload={"doc_count": doc_count, "simulate_failures": simulate_failures},
    )


@mcp.tool()
def query_vector_index(query_text: str, top_k: int = 3) -> dict[str, Any]:
    """Run cosine-similarity retrieval against the internal vector-db service on agent-net."""
    hits = _RUNTIME.vector_db.query(query_text=query_text, top_k=top_k)
    return {"query": query_text, "top_k": top_k, "hits": hits}


@mcp.tool()
def export_stack_health_receipt() -> dict[str, Any]:
    """Generate a tamper-evident SHA-256 health and compliance receipt for the 5-service stack."""
    return _RUNTIME.export_health_receipt()


if __name__ == "__main__":
    print("ComposeStack FastMCP tools registered:", [
        "validate_compose_topology",
        "dispatch_async_job",
        "query_vector_index",
        "export_stack_health_receipt",
    ])
