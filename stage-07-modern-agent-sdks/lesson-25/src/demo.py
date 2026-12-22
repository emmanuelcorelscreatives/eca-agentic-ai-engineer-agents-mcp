#!/usr/bin/env python3
"""CLI Demo for Lesson 25: OpenAI Agents SDK — Handoffs, Guardrails, Sessions & Native MCP."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.desk_agents import (
    run_input_guardrail_test,
    run_normal_multiturn,
    run_output_guardrail_test,
)


async def main() -> None:
    parser = argparse.ArgumentParser(description="OpenAI Agents SDK + Native MCP Demo")
    parser.add_argument(
        "--test-guardrails",
        action="store_true",
        help="Run InputGuardrailTripwireTriggered and OutputGuardrailTripwireTriggered proofs",
    )
    args = parser.parse_args()

    if args.test_guardrails:
        print("=== [GUARDRAIL 1] INPUT GUARDRAIL TRIPWIRE TEST ===")
        in_res = await run_input_guardrail_test()
        print(json.dumps(in_res, indent=2))
        print()
        print("=== [GUARDRAIL 2] OUTPUT GUARDRAIL TRIPWIRE TEST ===")
        out_res = await run_output_guardrail_test()
        print(json.dumps(out_res, indent=2))
        return

    db_path = Path("data/desk_sessions.db")
    res = await run_normal_multiturn(db_path=db_path)
    print("=== OPENAI AGENTS SDK + NATIVE MCP MULTI-TURN RUN ===")
    print(f"MCP Server     : {res['mcp_server']} ({len(res['mcp_tools_discovered'])} tools: {', '.join(res['mcp_tools_discovered'])})")
    print(f"SQLiteSession  : {res['session_id']} -> {res['db_path']} ({res['stored_session_items']} items persisted)")
    print(f"Guardrails     : input={res['guardrails']['input']} | output={res['guardrails']['output']}")
    for turn in res["turns"]:
        print(f"\n--- Turn {turn['turn']} ---")
        print(f"User           : {turn['prompt']}")
        print(f"Handoffs       : {', '.join(turn['handoffs']) or 'none'}")
        print(f"MCP Tool Calls : {', '.join(tc['tool'] for tc in turn['tool_calls']) or 'none'}")
        print(f"Final Agent    : {turn['final_agent']}")
        print(f"Response       : {turn['final_output']}")


if __name__ == "__main__":
    asyncio.run(main())
