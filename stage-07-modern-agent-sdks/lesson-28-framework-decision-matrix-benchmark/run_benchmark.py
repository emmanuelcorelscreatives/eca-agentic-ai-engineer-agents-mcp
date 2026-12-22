"""CLI 4-stack live benchmark harness: Pure Python vs LangGraph vs Agents SDK vs CrewAI."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent
DEFAULT_BASE_URL = "http://127.0.0.1:8028/v1"
BENCH_LATENCY_MS = float(os.environ.get("BENCH_LATENCY_MS", "15"))

STACKS = [
    ("pure_python", "Pure Python", "stacks.pure_python_stack", LAB_DIR / "stacks" / "pure_python_stack.py", 3),
    ("langgraph", "LangGraph", "stacks.langgraph_stack", LAB_DIR / "stacks" / "langgraph_stack.py", 3),
    ("openai_agents_sdk", "OpenAI Agents SDK", "stacks.agents_sdk_stack", LAB_DIR / "stacks" / "agents_sdk_stack.py", 3),
    ("crewai", "CrewAI", "stacks.crewai_stack", LAB_DIR / "stacks" / "crewai_stack.py", 3),
]


def count_loc(path: Path) -> int:
    """Count non-blank, non-comment implementation lines of code."""
    total = 0
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            total += 1
    return total


def _benchmark_one_stack(
    key: str,
    name: str,
    module_name: str,
    source_path: Path,
    expected_llm_calls: int,
    runs: int,
    incident_id: str,
    base_url: str,
) -> dict:
    """Measure cold-start import, overhead, peak memory, and schema parity in a clean subprocess."""
    probe_code = f"""
import importlib, json, resource, time, tracemalloc
t0 = time.perf_counter()
mod = importlib.import_module({module_name!r})
cold_start_ms = (time.perf_counter() - t0) * 1000.0

tracemalloc.start()
durations_ms = []
passes = 0
sample_output = None
for _ in range({runs}):
    r0 = time.perf_counter()
    dec = mod.run_triage({incident_id!r}, base_url={base_url!r})
    durations_ms.append((time.perf_counter() - r0) * 1000.0)
    sample_output = dec.model_dump()
    passes += 1
_, peak_bytes = tracemalloc.get_traced_memory()
tracemalloc.stop()
rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
print("BENCH_JSON:" + json.dumps({{
    "cold_start_ms": round(cold_start_ms, 2),
    "avg_total_ms": round(sum(durations_ms) / len(durations_ms), 2),
    "min_total_ms": round(min(durations_ms), 2),
    "peak_mem_mb": round(peak_bytes / (1024 * 1024), 2),
    "rss_mb": round(rss_mb, 1),
    "schema_passes": passes,
    "sample_output": sample_output,
}}))
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(LAB_DIR)
    env["CREWAI_DISABLE_TELEMETRY"] = "true"
    env["OTEL_SDK_DISABLED"] = "true"
    out = subprocess.check_output(
        [sys.executable, "-c", probe_code],
        cwd=str(LAB_DIR),
        env=env,
        stderr=subprocess.DEVNULL,
        text=True,
        timeout=180,
    )
    json_line = next(line.split("BENCH_JSON:", 1)[1] for line in reversed(out.splitlines()) if "BENCH_JSON:" in line)
    data = json.loads(json_line)
    llm_floor_ms = expected_llm_calls * BENCH_LATENCY_MS
    overhead_ms = max(0.5, round(data["avg_total_ms"] - llm_floor_ms, 2))
    return {
        "key": key,
        "name": name,
        "runs": runs,
        "cold_start_ms": data["cold_start_ms"],
        "avg_total_ms": data["avg_total_ms"],
        "overhead_ms": overhead_ms,
        "peak_mem_mb": data["peak_mem_mb"],
        "rss_mb": data["rss_mb"],
        "loc": count_loc(source_path),
        "schema_passes": data["schema_passes"],
        "sample_output": data["sample_output"],
    }


def run_full_benchmark(
    runs: int = 5,
    incident_id: str = "INC-4028",
    base_url: str = DEFAULT_BASE_URL,
    save_path: Path | None = None,
) -> dict:
    """Run all 4 real stacks sequentially against the identical local gateway."""
    results = []
    for key, name, mod_name, src_path, llm_calls in STACKS:
        results.append(
            _benchmark_one_stack(
                key=key,
                name=name,
                module_name=mod_name,
                source_path=src_path,
                expected_llm_calls=llm_calls,
                runs=runs,
                incident_id=incident_id,
                base_url=base_url,
            )
        )
    canonical = results[0]["sample_output"]
    parity = all(r["sample_output"] == canonical for r in results)
    report = {
        "incident_id": incident_id,
        "runs": runs,
        "gateway_latency_ms": BENCH_LATENCY_MS,
        "output_parity": parity,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "results": results,
    }
    target = save_path or (LAB_DIR / "benchmark_report.json")
    target.write_text(json.dumps(report, indent=2) + "\n")
    return report


def print_table(report: dict) -> None:
    print(f"\n4-Stack Live Benchmark | Incident: {report['incident_id']} | Runs/Stack: {report['runs']} | Gateway Latency: {report['gateway_latency_ms']} ms")
    print("=" * 98)
    print(f"{'Framework':<20} {'Import ms':>11} {'Total ms':>11} {'Overhead ms':>13} {'Peak MB':>10} {'RSS MB':>9} {'LOC':>6} {'Schema':>8}")
    print("-" * 98)
    for r in report["results"]:
        print(
            f"{r['name']:<20} {r['cold_start_ms']:>11.2f} {r['avg_total_ms']:>11.2f} "
            f"{r['overhead_ms']:>13.2f} {r['peak_mem_mb']:>10.2f} {r['rss_mb']:>9.1f} "
            f"{r['loc']:>6d} {r['schema_passes']:>4d}/{r['runs']:<3d}"
        )
    print("=" * 98)
    print(f"Exact TriageDecision JSON Parity Across All 4 Stacks: {'PASS (4/4 identical)' if report['output_parity'] else 'FAIL'}")
    print(f"Saved report -> {LAB_DIR / 'benchmark_report.json'}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 4-stack Agent Framework live benchmark")
    parser.add_argument("--runs", type=int, default=5, help="Iterations per stack")
    parser.add_argument("--incident", default="INC-4028", help="Incident ID (INC-4028, INC-4031, INC-4035)")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Local OpenAI-compatible gateway URL")
    args = parser.parse_args()
    report = run_full_benchmark(runs=args.runs, incident_id=args.incident, base_url=args.base_url)
    print_table(report)


if __name__ == "__main__":
    main()
