#!/usr/bin/env python3
"""ComposeStack End-to-End CLI Pipeline Demo (Port 8058)."""
from pathlib import Path
from composestack_core import ComposeStackRuntime
from composestack_mcp import (
    validate_compose_topology,
    dispatch_async_job,
    query_vector_index,
    export_stack_health_receipt,
)


def main() -> None:
    print("=" * 72)
    print("  COMPOSESTACK — PRODUCTION DOCKER COMPOSE & MULTI-MCP PIPELINE")
    print("=" * 72)

    runtime = ComposeStackRuntime(Path(__file__).resolve().parent)

    val = runtime.validator.validate()
    print(f"\n[1] Compose Topology Audit: {val['passed_gates']}/{val['total_gates']} gates PASSED")
    for g in val["gates"]:
        print(f"    - {g['gate']}: {'PASS' if g['passed'] else 'FAIL'} ({g['detail']})")
    print(f"    - Boot Waves (Kahn topological sort): {val['boot_waves']}")

    boot = runtime.boot_stack()
    print(f"\n[2] Dependency-Ordered Stack Boot: {boot['stack_status']} ({boot['healthy_services']}/{boot['total_services']})")
    for entry in boot["boot_log"]:
        print(f"    Wave {entry['wave']} | {entry['service']:<13} -> {entry['status']} ({entry['health_latency_ms']} ms)")

    hits = runtime.vector_db.query("service_healthy vector-db network isolation non-root", top_k=3)
    print("\n[3] Internal vector-db:6333 Retrieval (Top 3):")
    for h in hits:
        print(f"    - {h['id']} ({h['title']}): cosine={h['score']:.4f}")

    j1 = runtime.worker_queue.dispatch("job-sync-001", "embed_runbooks", {"doc_count": 24, "simulate_failures": 1})
    j2 = runtime.worker_queue.dispatch("job-poison-002", "corrupt_pdf_ingest", {"doc_count": 1, "simulate_failures": 5})
    print("\n[4] Async worker-queue Dispatch (Non-blocking API < 2 ms):")
    print(f"    - {j1['job_id']}: status={j1['status']} attempts={j1['attempts']}/{j1['max_retries']} dispatch={j1['dispatch_ms']}ms")
    print(f"    - {j2['job_id']}: status={j2['status']} attempts={j2['attempts']}/{j2['max_retries']} error={j2['error']}")

    rec = runtime.export_health_receipt()
    verified = runtime.verify_health_receipt(rec)
    print("\n[5] SHA-256 Stack Health Receipt:")
    print(f"    - sha256: {rec['sha256']}")
    print(f"    - verified: {verified} | healthy={rec['payload']['healthy_services']}/5 | completed={rec['payload']['queue_completed']} | dlq={rec['payload']['queue_dead_letter']}")

    mcp_val = validate_compose_topology()
    mcp_hits = query_vector_index("worker-queue dead-letter retries", top_k=2)
    mcp_job = dispatch_async_job("job-mcp-003", "reindex_faq", doc_count=8, simulate_failures=0)
    mcp_rec = export_stack_health_receipt()
    print("\n[6] FastMCP 4-Tool Parity Check:")
    print(f"    - validate_compose_topology: {mcp_val['passed_gates']}/{mcp_val['total_gates']} passed")
    print(f"    - query_vector_index top hit: {mcp_hits['hits'][0]['id']} (cosine={mcp_hits['hits'][0]['score']:.4f})")
    print(f"    - dispatch_async_job: {mcp_job['job_id']} -> {mcp_job['status']}")
    print(f"    - export_stack_health_receipt: sha256={mcp_rec['sha256'][:16]}... verified={mcp_rec['verified']}")


if __name__ == "__main__":
    main()
