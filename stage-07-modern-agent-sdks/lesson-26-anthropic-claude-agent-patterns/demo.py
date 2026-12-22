"""CLI runner for Lesson 26: Anthropic / Claude Agent Patterns."""

from __future__ import annotations

import argparse
import json
import os
import sys

from agent_patterns import (
    DEFAULT_BASE_URL,
    build_client,
    run_computer_use_workflow,
    run_subagent_delegation,
    run_tool_use_loop,
)

CYAN = "\033[1;36m"
AMBER = "\033[1;33m"
GREEN = "\033[1;32m"
RED = "\033[1;31m"
RESET = "\033[0m"


def print_tool_use(res: dict) -> None:
    print(f"\n{CYAN}=== PATTERN 1: Structured tool_use / tool_result Loop ==={RESET}")
    for turn in res["turns"]:
        badge = f"{AMBER}tool_use{RESET}" if turn["stop_reason"] == "tool_use" else f"{GREEN}end_turn{RESET}"
        print(
            f"  Turn {turn['turn']} | id={turn['message_id']} | stop_reason={badge} "
            f"| tokens={turn['input_tokens']}in/{turn['output_tokens']}out"
        )
        for call in turn["tool_calls"]:
            print(f"    -> tool_use  {call['id']}  {call['name']}({json.dumps(call['input'])})")
            print(f"    <- tool_result {json.dumps(call['result'])}")
    print(f"{GREEN}Final Answer:{RESET} {res['final_answer']}")
    print(
        f"Total tokens: {res['total_input_tokens']} input + {res['total_output_tokens']} output "
        f"| Messages: {res['message_count']}"
    )


def print_subagents(res: dict) -> None:
    print(f"\n{CYAN}=== PATTERN 2: Subagent Delegation & Isolated Context Windows ==={RESET}")
    print(f"  Ticket: {res['incident_ticket']}")
    print(f"  Orchestrator Context: {res['orchestrator_messages']} messages | {res['orchestrator_tokens']} tokens")
    for sub in res["subagents"]:
        print(
            f"  -> {AMBER}{sub['name']}{RESET} | isolated_msgs={sub['isolated_message_count']} "
            f"| internal={sub['internal_tokens']} tok -> returned={sub['returned_summary_tokens']} tok"
        )
        print(f"     summary: {json.dumps(sub['summary'])}")
    print(f"{GREEN}Context Tokens Saved in Orchestrator:{RESET} {res['tokens_saved_in_orchestrator']} tokens")
    print(f"{GREEN}Orchestrator Decision:{RESET} {res['final_decision']}")


def print_computer_use(res: dict) -> None:
    print(f"\n{CYAN}=== PATTERN 3: Sandboxed Computer-Use + Safety Policy Gate ==={RESET}")
    for i, step in enumerate(res["steps"], 1):
        status = f"{GREEN}ALLOW{RESET}" if step["allowed"] else f"{RED}BLOCK{RESET}"
        coord_str = f" coord={step['coordinate']}" if step["coordinate"] else ""
        text_str = f" text={step['text']!r}" if step["text"] else ""
        print(f"  Step {i}: [{status}] {step['action']}{coord_str}{text_str} -> {step['verdict']}")
        print(f"          {step['reason']}")
    print(
        f"Summary: {GREEN}{res['allowed_count']} allowed{RESET}, "
        f"{RED}{res['blocked_count']} blocked (approval required){RESET}"
    )
    print(f"{GREEN}Agent Report:{RESET} {res['final_summary']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Lesson 26 Claude Agent Patterns")
    parser.add_argument(
        "--pattern",
        choices=["tool_use", "subagents", "computer_use", "all"],
        default="all",
    )
    parser.add_argument("--live", action="store_true", help="Use live Anthropic API via ANTHROPIC_API_KEY")
    args = parser.parse_args()

    base_url = None if args.live else os.environ.get("CLAUDE_GATEWAY_URL", DEFAULT_BASE_URL)
    client = build_client(base_url=base_url)

    if args.pattern in ("tool_use", "all"):
        res = run_tool_use_loop(client, "Diagnose why checkout-api error rate spiked.")
        print_tool_use(res)
    if args.pattern in ("subagents", "all"):
        res = run_subagent_delegation(client)
        print_subagents(res)
    if args.pattern in ("computer_use", "all"):
        res = run_computer_use_workflow(client)
        print_computer_use(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
