#!/usr/bin/env python3
"""SentinelPR Autonomous Pull-Request Code Reviewer & Security Agent.
Connects to mcp_pr_security_server.py over stdio and executes the 4-stage review pipeline."""

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

BASE_DIR = Path(__file__).resolve().parent
SERVER_SCRIPT = BASE_DIR / "mcp_pr_security_server.py"
TRACE_FILE = BASE_DIR / "review_trace.jsonl"
STATE_FILE = BASE_DIR / "last_review_state.json"


async def review_pull_request(pr_id: str, diff_path: str, output_dir: str = "reports") -> dict:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_SCRIPT)],
        cwd=str(BASE_DIR),
    )
    trace = []

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools_resp = await session.list_tools()
            tool_names = [t.name for t in tools_resp.tools]

            async def call_mcp(name: str, args: dict) -> dict:
                res = await session.call_tool(name, arguments=args)
                raw_text = res.content[0].text
                parsed = json.loads(raw_text)
                entry = {
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "pr_id": pr_id,
                    "tool": name,
                    "args": {k: (v if len(str(v)) < 80 else "<json_payload>") for k, v in args.items()},
                    "summary": _summarize(name, parsed),
                }
                trace.append(entry)
                return parsed

            parsed_diff = await call_mcp("parse_pr_diff", {"diff_path": diff_path})
            scan_res = await call_mcp("run_security_scan", {"diff_path": diff_path})
            gate_res = await call_mcp(
                "evaluate_merge_gate",
                {"findings_json": json.dumps(scan_res), "block_on": ["CRITICAL", "HIGH"]},
            )
            report_res = await call_mcp(
                "generate_review_report",
                {
                    "pr_id": pr_id,
                    "diff_path": diff_path,
                    "findings_json": json.dumps(scan_res),
                    "gate_json": json.dumps(gate_res),
                    "output_dir": output_dir,
                },
            )

    state = {
        "pr_id": pr_id,
        "diff_path": diff_path,
        "tools_discovered": tool_names,
        "diff": parsed_diff,
        "scan": scan_res,
        "gate": gate_res,
        "report": report_res,
        "trace": trace,
    }
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    with TRACE_FILE.open("a", encoding="utf-8") as fh:
        for row in trace:
            fh.write(json.dumps(row) + "\n")
    return state


def _summarize(tool_name: str, data: dict) -> str:
    if tool_name == "parse_pr_diff":
        return f"{data['files_changed']} files, +{data['total_added']} lines"
    if tool_name == "run_security_scan":
        c = data["counts"]
        return f"{c['total']} findings (C:{c['CRITICAL']} H:{c['HIGH']} M:{c['MEDIUM']})"
    if tool_name == "evaluate_merge_gate":
        return f"{data['decision']} ({data['gate_status']}, score {data['audit_score']}/100)"
    if tool_name == "generate_review_report":
        return f"Saved {data['report_json']} ({data['inline_comment_count']} inline comments)"
    return "ok"


def print_review_summary(state: dict):
    c = state["scan"]["counts"]
    g = state["gate"]
    print(f"=== SentinelPR Review: {state['pr_id']} ({state['diff_path']}) ===")
    print(f"MCP Tools Connected : {', '.join(state['tools_discovered'])}")
    print(f"Diff Parsed         : {state['diff']['files_changed']} files, +{state['diff']['total_added']} added lines")
    print(f"Security Findings   : {c['total']} total -> {c['CRITICAL']} Critical, {c['HIGH']} High, {c['MEDIUM']} Medium")
    for f in state["scan"]["findings"]:
        print(f"  - [{f['severity']:8s}] {f['cwe']:7s} | {f['file']}:{f['line']} | {f['message']}")
    print(f"Merge Gate Decision : {g['decision']} ({g['gate_status']}) | Audit Score: {g['audit_score']}/100")
    print(f"Artifacts Written   : {state['report']['report_json']}, {state['report']['summary_md']}\n")


async def main():
    if TRACE_FILE.exists():
        TRACE_FILE.unlink()

    mode = sys.argv[1] if len(sys.argv) > 1 else "both"
    if mode in ("vulnerable", "both"):
        s1 = await review_pull_request("PR-142-vulnerable", "sample_pr/pr_142.diff")
        print_review_summary(s1)
    if mode in ("fixed", "both"):
        s2 = await review_pull_request("PR-142-remediated", "sample_pr/pr_142_fixed.diff")
        print_review_summary(s2)


if __name__ == "__main__":
    asyncio.run(main())
