#!/usr/bin/env python3
"""Pure-Python Multi-Tool AI Agent (File, Shell, SQL, HTTP) powered by xAI Grok."""

import argparse
import json
import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

from safe_tools import TOOL_REGISTRY, TOOL_SCHEMAS, run_blocked_probes

load_dotenv()

MODEL = "grok-4.20-0309-non-reasoning"
MAX_STEPS = 8
DEFAULT_PROMPT = (
    "Perform an ops triage for payments-api: "
    "1) check its live health at http://127.0.0.1:8768/health/payments-api, "
    "2) query all OPEN P1 incidents from the incidents table in SQLite, "
    "3) read payments_runbook.md inside sandbox_docs, and "
    "4) check current disk usage with df. "
    "Return a concise triage brief citing exact metrics, incident IDs, SLA, and disk usage."
)
REPORT_PATH = Path(__file__).resolve().parent / "last_triage_report.json"


def run_multi_tool_agent(user_prompt: str = DEFAULT_PROMPT) -> dict:
    client = OpenAI(
        api_key=os.environ["XAI_API_KEY"],
        base_url="https://api.x.ai/v1",
    )
    messages = [
        {
            "role": "system",
            "content": (
                "You are a careful Site Reliability AI Agent. Use all four safe tools "
                "(fetch_service_health, query_ops_db, read_workspace_file, run_safe_command) "
                "to gather verified facts before writing your concise ops triage brief."
            ),
        },
        {"role": "user", "content": user_prompt},
    ]
    trace = []

    for step in range(1, MAX_STEPS + 1):
        resp = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0.0,
        )
        msg = resp.choices[0].message
        messages.append(msg)

        if not msg.tool_calls:
            final_text = (msg.content or "").strip()
            result = {"steps": step, "tools_used": len(trace), "trace": trace, "final_answer": final_text}
            REPORT_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
            return result

        for tc in msg.tool_calls:
            name = tc.function.name
            args = json.loads(tc.function.arguments or "{}")
            fn = TOOL_REGISTRY.get(name)
            if fn is None:
                obs = json.dumps({"status": "error", "error": f"Unknown tool: {name}"})
            else:
                obs = fn(**args)
            trace.append({"step": step, "tool": name, "args": args, "observation": json.loads(obs)})
            print(f"[Step {step}] TOOL {name}({json.dumps(args)}) -> {json.loads(obs).get('status', 'ok').upper()}", flush=True)
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": obs})

    raise RuntimeError("Exceeded MAX_STEPS without a final answer.")


def main():
    parser = argparse.ArgumentParser(description="Safe Multi-Tool AI Agent (Lesson 7)")
    parser.add_argument("--test-guardrails", action="store_true", help="Run 4 blocked safety probes")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT, help="Ops triage prompt")
    args = parser.parse_args()

    if args.test_guardrails:
        print("=== RUNNING 4 DEFENSE-IN-DEPTH GUARDRAIL PROBES ===")
        for item in run_blocked_probes():
            print(f"BLOCKED [{item['tool']}] args={json.dumps(item['args'])}")
            print(f"  -> {json.dumps(item['result'])}")
        return

    print("=== RUNNING LIVE MULTI-TOOL AGENT (xAI Grok) ===")
    result = run_multi_tool_agent(args.prompt)
    print(f"\nCompleted in {result['steps']} turns across {result['tools_used']} tool calls.\n")
    print("=== OPS TRIAGE BRIEF ===")
    print(result["final_answer"])


if __name__ == "__main__":
    main()
