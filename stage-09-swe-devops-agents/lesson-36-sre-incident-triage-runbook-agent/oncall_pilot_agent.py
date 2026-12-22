#!/usr/bin/env python3
"""OnCallPilot — Autonomous SRE Incident Triage & Runbook Agent over MCP stdio."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_sre_server import reset_incident_env

BASE_DIR = Path(__file__).resolve().parent


async def run_oncall_pilot(incident_id: str = "INC-9042", reset: bool = False) -> dict:
    if reset:
        reset_incident_env()

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(BASE_DIR / "mcp_sre_server.py")],
        cwd=str(BASE_DIR),
    )

    report: dict = {"incident_id": incident_id}

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools = await session.list_tools()
            report["tools_discovered"] = [t.name for t in tools.tools]

            async def call_tool(name: str, args: dict) -> dict:
                res = await session.call_tool(name, args)
                return json.loads(res.content[0].text)

            telemetry = await call_tool("correlate_incident_telemetry", {"incident_id": incident_id})
            report["telemetry"] = telemetry

            rb99_check = await call_tool(
                "select_approved_runbook",
                {"root_cause": telemetry["root_cause"], "requested_runbook_id": "RB-99"},
            )
            report["guardrail_rb99"] = rb99_check

            selected = await call_tool(
                "select_approved_runbook",
                {"root_cause": telemetry["root_cause"]},
            )
            report["selected_runbook"] = selected

            execution = await call_tool(
                "execute_runbook_step",
                {"incident_id": incident_id, "runbook_id": selected["runbook_id"]},
            )
            report["execution"] = execution

            timeline = await call_tool("publish_incident_timeline", {"incident_id": incident_id})
            report["timeline"] = timeline

    return report


def print_human_summary(rep: dict) -> None:
    tel = rep["telemetry"]
    rb99 = rep["guardrail_rb99"]
    sel = rep["selected_runbook"]
    exe = rep["execution"]
    tl = rep["timeline"]

    print("=" * 72)
    print(f" OnCallPilot SRE Agent — {rep['incident_id']} ({tel['severity']} -> {exe['status']})")
    print("=" * 72)
    print(f"[MCP] Connected over stdio · Tools: {', '.join(rep['tools_discovered'])}")
    print(f"[1/5] TELEMETRY CORRELATION -> Root Cause: {tel['root_cause']} (confidence={tel['confidence']})")
    print(f"      Alert: p99={tel['p99_latency_ms']}ms | 503={tel['error_503_rate_pct']}% | deploy={tel['suspect_deploy']} | leaked_idle_tx={tel['idle_tx_leaked']}")
    print(f"[2/5] GUARDRAIL CHECK (RB-99) -> {rb99['policy_decision']} ({rb99['tier']})")
    print(f"[3/5] RUNBOOK SELECTED -> {sel['runbook_id']} ({sel['tier']}): {sel['title']}")
    print(f"[4/5] RUNBOOK EXECUTED -> Steps: {', '.join(exe['steps_completed'])}")
    print(f"      SLO RECOVERY: p99 4820ms -> {exe['p99_latency_ms']}ms | 503 34.8% -> {exe['error_503_rate_pct']}% | pool_max=80 | deploy={exe['deploy_version']}")
    print(f"[5/5] TIMELINE PUBLISHED -> MTTD={tl['mttd_seconds']}s | MTTR={tl['mttr_seconds']}s | STATUS={tl['final_status']}")
    print(f"      Reports: {Path(tl['json_report']).name}, {Path(tl['markdown_report']).name}")
    print("=" * 72)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run OnCallPilot SRE Incident Agent over MCP stdio")
    parser.add_argument("--incident", default="INC-9042")
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    rep = asyncio.run(run_oncall_pilot(incident_id=args.incident, reset=args.reset))
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print_human_summary(rep)


if __name__ == "__main__":
    main()
