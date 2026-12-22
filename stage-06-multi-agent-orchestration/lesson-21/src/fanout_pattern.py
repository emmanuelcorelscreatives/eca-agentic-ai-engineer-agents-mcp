"""Pattern 2: Async Parallel Fan-Out / Gather with Sequential vs. Parallel Benchmark."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, asdict
import time


@dataclass
class SpecialistFinding:
    agent: str
    focus: str
    status: str
    latency_ms: float
    summary: str
    findings: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class FanOutBenchmark:
    artifact: str
    sequential_ms: float
    parallel_ms: float
    speedup: float
    findings: list[SpecialistFinding]

    def to_dict(self) -> dict:
        return {
            "artifact": self.artifact,
            "sequential_ms": self.sequential_ms,
            "parallel_ms": self.parallel_ms,
            "speedup": self.speedup,
            "findings": [f.to_dict() for f in self.findings],
        }


async def run_security_auditor(artifact: str, delay_s: float = 0.18) -> SpecialistFinding:
    t0 = time.perf_counter()
    await asyncio.sleep(delay_s)
    elapsed = round((time.perf_counter() - t0) * 1000, 1)
    return SpecialistFinding(
        agent="SecurityAuditor",
        focus="Auth, Secrets & Injection",
        status="WARN",
        latency_ms=elapsed,
        summary=f"Scanned {artifact}: 1 medium auth-header finding.",
        findings=[
            "Enforce strict CORS allowlist on /v2/checkout",
            "Rotate JWT signing key every 30 days via KMS",
        ],
    )


async def run_performance_profiler(artifact: str, delay_s: float = 0.22) -> SpecialistFinding:
    t0 = time.perf_counter()
    await asyncio.sleep(delay_s)
    elapsed = round((time.perf_counter() - t0) * 1000, 1)
    return SpecialistFinding(
        agent="PerformanceProfiler",
        focus="Latency, N+1 Queries & Memory",
        status="WARN",
        latency_ms=elapsed,
        summary=f"Profiled {artifact}: p99 drops 64% with batching.",
        findings=[
            "Replace per-item SQL lookup with single IN-clause batch",
            "Cache immutable pricing catalog for 300 seconds",
        ],
    )


async def run_compliance_checker(artifact: str, delay_s: float = 0.16) -> SpecialistFinding:
    t0 = time.perf_counter()
    await asyncio.sleep(delay_s)
    elapsed = round((time.perf_counter() - t0) * 1000, 1)
    return SpecialistFinding(
        agent="ComplianceChecker",
        focus="PII Redaction & Audit Logging",
        status="PASS",
        latency_ms=elapsed,
        summary=f"Verified {artifact}: SOC2 & GDPR controls met.",
        findings=[
            "Zero raw PII written to structured application logs",
            "Audit retention policy verified at 365 days",
        ],
    )


async def run_sequential(artifact: str) -> tuple[float, list[SpecialistFinding]]:
    """Run all 3 specialist agents one after another (baseline)."""
    t0 = time.perf_counter()
    r1 = await run_security_auditor(artifact)
    r2 = await run_performance_profiler(artifact)
    r3 = await run_compliance_checker(artifact)
    total_ms = round((time.perf_counter() - t0) * 1000, 1)
    return total_ms, [r1, r2, r3]


async def run_parallel_fanout(artifact: str) -> tuple[float, list[SpecialistFinding]]:
    """Fan out to all 3 independent specialist agents concurrently with asyncio.gather."""
    t0 = time.perf_counter()
    results = list(
        await asyncio.gather(
            run_security_auditor(artifact),
            run_performance_profiler(artifact),
            run_compliance_checker(artifact),
        )
    )
    total_ms = round((time.perf_counter() - t0) * 1000, 1)
    return total_ms, results


async def benchmark_fanout(artifact: str = "payments-api v2.4 PR #418") -> FanOutBenchmark:
    """Compare Sequential execution against Async Parallel Fan-Out."""
    seq_ms, _ = await run_sequential(artifact)
    par_ms, findings = await run_parallel_fanout(artifact)
    speedup = round(seq_ms / max(par_ms, 0.1), 2)
    return FanOutBenchmark(
        artifact=artifact,
        sequential_ms=seq_ms,
        parallel_ms=par_ms,
        speedup=speedup,
        findings=findings,
    )
