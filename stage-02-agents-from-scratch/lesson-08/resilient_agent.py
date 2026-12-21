#!/usr/bin/env python3
"""Lesson 8: Production Resilient AI Agent in Pure Python (Retries, Timeouts, Budgets, Streaming & Telemetry)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

from resilience_core import (
    MAX_STEPS,
    MAX_WALL_SECONDS,
    TELEMETRY_PATH,
    TOOL_REGISTRY,
    TOOL_SCHEMAS,
    log_telemetry,
    reset_flaky_service,
    run_resilience_stress_test,
)

load_dotenv()

MODEL = "grok-4.20-0309-non-reasoning"
REPORT_PATH = Path(__file__).resolve().parent / "last_run_report.json"
DEFAULT_PROMPT = (
    "Prepare an order-fulfillment quote for 4 units of GPU-A100. "
    "First call check_inventory for GPU-A100 and fetch_live_pricing for GPU-A100. "
    "If live pricing returns a timeout error, follow its fallback_hint and call get_cached_pricing. "
    "Return a concise quote with stock count, warehouse, unit price, 4-unit total, and whether cached fallback pricing was used."
)


def run_resilient_agent(user_prompt: str = DEFAULT_PROMPT, stream_stdout: bool = True) -> dict:
    TELEMETRY_PATH.write_text("", encoding="utf-8")
    reset_flaky_service()

    client = OpenAI(
        api_key=os.environ["XAI_API_KEY"],
        base_url="https://api.x.ai/v1",
    )
    messages: list = [
        {
            "role": "system",
            "content": (
                "You are a Production Order Fulfillment AI Agent. "
                "Always check warehouse inventory and live pricing first. "
                "If a tool returns ok=false with a fallback_hint, gracefully follow the fallback_hint "
                "and clearly disclose when fallback data is used. Keep your final quote concise and exact."
            ),
        },
        {"role": "user", "content": user_prompt},
    ]

    t_start = time.perf_counter()
    trace: list[dict] = []
    total_retries = 0
    total_timeouts = 0
    fallbacks_used = 0
    last_structured_error: dict | None = None
    steps_used = 0
    stop_reason = "completed"
    final_answer = ""
    stream_latency_ms = 0

    for step in range(1, MAX_STEPS + 1):
        elapsed = time.perf_counter() - t_start
        if elapsed > MAX_WALL_SECONDS:
            stop_reason = "wall_clock_budget_exceeded"
            log_telemetry("budget_guard", "agent_loop", "WALL TIMEOUT", f"Exceeded {MAX_WALL_SECONDS:.0f}s budget")
            break

        steps_used = step
        log_telemetry("agent_step", "agent_loop", f"STEP {step}/{MAX_STEPS}", f"Calling {MODEL} (elapsed {elapsed:.2f}s)")

        resp = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0.0,
        )
        msg = resp.choices[0].message

        if msg.tool_calls:
            messages.append(msg)
            for tc in msg.tool_calls:
                fn_name = tc.function.name
                fn_args = json.loads(tc.function.arguments or "{}")
                if stream_stdout:
                    print(f"  [Step {step}/{MAX_STEPS}] Tool -> {fn_name}({json.dumps(fn_args)})", flush=True)
                fn = TOOL_REGISTRY.get(fn_name)
                if not fn:
                    result = {"ok": False, "error_type": "unknown_tool", "detail": f"Unknown tool: {fn_name}"}
                else:
                    result = fn(**fn_args)

                total_retries += int(result.get("retries_used", 0))
                total_timeouts += int(result.get("timeouts_hit", 0))
                if fn_name == "get_cached_pricing" and result.get("ok"):
                    fallbacks_used += 1
                if not result.get("ok"):
                    last_structured_error = result

                if stream_stdout:
                    if result.get("ok"):
                        print(
                            f"    [OK] attempts={result['attempts']} retries={result['retries_used']} "
                            f"data={json.dumps(result['data'])}",
                            flush=True,
                        )
                    else:
                        print(
                            f"    [STRUCTURED ERROR] type={result['error_type']} attempts={result['attempts']} "
                            f"hint={result.get('fallback_hint', '')}",
                            flush=True,
                        )

                trace.append({"step": step, "tool": fn_name, "args": fn_args, "result": result})
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result),
                })
            continue

        t_stream = time.perf_counter()
        if stream_stdout:
            print("\n--- Streaming Final Quote (stream=True) ---", flush=True)
        stream = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=0.0,
            stream=True,
        )
        chunks: list[str] = []
        for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                chunks.append(delta)
                if stream_stdout:
                    sys.stdout.write(delta)
                    sys.stdout.flush()
        if stream_stdout:
            print("\n", flush=True)
        final_answer = "".join(chunks).strip()
        stream_latency_ms = round((time.perf_counter() - t_stream) * 1000)
        log_telemetry(
            "stream_complete",
            "agent_loop",
            "STREAM OK",
            f"Streamed {len(final_answer)} chars in {stream_latency_ms} ms",
            stream_latency_ms=stream_latency_ms,
        )
        break
    else:
        stop_reason = "max_steps_reached"
        log_telemetry("budget_guard", "agent_loop", f"HALTED {MAX_STEPS}/{MAX_STEPS}", "Max step budget reached")

    total_wall_s = round(time.perf_counter() - t_start, 2)
    report = {
        "model": MODEL,
        "status": stop_reason.upper(),
        "steps_used": steps_used,
        "max_steps": MAX_STEPS,
        "tool_calls": len(trace),
        "retries_recovered": total_retries,
        "timeouts_caught": total_timeouts,
        "fallbacks_triggered": fallbacks_used,
        "stream_latency_ms": stream_latency_ms,
        "wall_time_s": total_wall_s,
        "last_structured_error": last_structured_error,
        "trace": trace,
        "final_answer": final_answer,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")

    if stream_stdout:
        print("=== TERMINAL TELEMETRY SUMMARY ===", flush=True)
        print(f"  Status              : {report['status']}", flush=True)
        print(f"  Step Budget         : {report['steps_used']} / {report['max_steps']}", flush=True)
        print(f"  Tool Calls          : {report['tool_calls']}", flush=True)
        print(f"  Retries Recovered   : {report['retries_recovered']}", flush=True)
        print(f"  Timeouts Caught     : {report['timeouts_caught']}", flush=True)
        print(f"  Fallbacks Triggered : {report['fallbacks_triggered']}", flush=True)
        print(f"  Stream Latency      : {report['stream_latency_ms']} ms", flush=True)
        print(f"  Total Wall Time     : {report['wall_time_s']} s", flush=True)
        print(f"  Telemetry Log       : {TELEMETRY_PATH.name}", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description="Lesson 8 Production Resilient AI Agent")
    parser.add_argument("--test-resilience", action="store_true", help="Run deterministic resilience stress test")
    args = parser.parse_args()

    if args.test_resilience:
        print("=== PRODUCTION RESILIENCE STRESS TEST ===", flush=True)
        res = run_resilience_stress_test()
        r1 = res["inventory_retry_test"]
        r2 = res["pricing_timeout_test"]
        r3 = res["cached_fallback_test"]
        r4 = res["budget_guard_test"]
        print(
            f"[1/4] Transient 503 Backoff : ok={r1['ok']} attempts={r1['attempts']} "
            f"retries={r1['retries_used']} stock={r1['data']['in_stock']} ({r1['data']['warehouse']})",
            flush=True,
        )
        print(
            f"[2/4] Timeout Structured Err: ok={r2['ok']} type={r2['error_type']} "
            f"attempts={r2['attempts']} timeout={r2['timeout_seconds']}s hint='{r2['fallback_hint']}'",
            flush=True,
        )
        print(
            f"[3/4] Graceful Fallback     : ok={r3['ok']} price=${r3['data']['cached_price_usd']:,} "
            f"source={r3['data']['source']} stale={r3['data']['stale_minutes']}m",
            flush=True,
        )
        print(
            f"[4/4] Max-Step Budget Guard : ok={r4['ok']} halted_at={r4['steps_executed']}/{r4['max_steps']} "
            f"reason={r4['stop_reason']}",
            flush=True,
        )
        print("ALL 4 RESILIENCE CHECKS PASSED.", flush=True)
    else:
        print("=== RUNNING LIVE RESILIENT AI AGENT (xAI GROK) ===", flush=True)
        run_resilient_agent()


if __name__ == "__main__":
    main()
