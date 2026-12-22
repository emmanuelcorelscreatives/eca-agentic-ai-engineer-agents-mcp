#!/usr/bin/env python3
"""PipeHealer Autonomous CI/CD Self-Healing Agent (MCP stdio client)."""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_cicd_server import TRACE_FILE, reset_pipeline_repo

LAB_DIR = Path(__file__).resolve().parent
STATE_FILE = LAB_DIR / "last_healer_state.json"


async def run_pipe_healer(reset_first: bool = True) -> dict:
    if reset_first:
        reset_pipeline_repo()
    TRACE_FILE.write_text("", encoding="utf-8")
    t_start = time.perf_counter()

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(LAB_DIR / "mcp_cicd_server.py")],
        cwd=str(LAB_DIR),
    )

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [t.name for t in tools.tools]

            async def call_json(name: str, args: dict) -> dict:
                res = await session.call_tool(name, args)
                text = res.content[0].text
                return json.loads(text)

            print(f"[PipeHealer] Connected to MCP server ({len(tool_names)} tools: {', '.join(tool_names)})")

            # Step 1: Run baseline failing pipeline (#408)
            baseline = await call_json("apply_and_rerun_pipeline", {"apply_fixes": False})
            print(
                f"[Step 1] Baseline Build #{baseline['build_id']}: {baseline['overall_status']} "
                f"({baseline['stages_passed']}/{baseline['stages_total']} stages passed)"
            )
            for st in baseline["stages"]:
                print(f"         - {st['stage']:17s} | {st['status']:6s} | exit={st['exit_code']} | {st['error_code']}")

            # Step 2: Inspect failing job log & classify root causes
            diagnosis = await call_json("inspect_failed_job", {"build_id": "408"})
            print(
                f"[Step 2] Diagnosed {diagnosis['failed_stage_count']} root causes: "
                f"{', '.join(diagnosis['root_causes'])}"
            )

            # Step 3: Propose bounded allowlisted patches + create atomic snapshot
            proposal = await call_json("propose_pipeline_fix", {"build_id": "408", "target_file": "all"})
            snap_id = proposal["snapshot_id"]
            print(
                f"[Step 3] Prepared {proposal['patch_count']} bounded patches "
                f"(snapshot={snap_id})"
            )

            # Step 4: Apply bounded fixes and re-run all 3 real CI stages -> #409 GREEN
            healed = await call_json(
                "apply_and_rerun_pipeline",
                {"snapshot_id": snap_id, "apply_fixes": True},
            )
            print(
                f"[Step 4] Healed Build #{healed['build_id']}: {healed['overall_status']} "
                f"({healed['stages_passed']}/{healed['stages_total']} stages passed)"
            )
            for st in healed["stages"]:
                print(f"         - {st['stage']:17s} | {st['status']:6s} | exit={st['exit_code']} | {st['detail']}")

            # Step 5: Record structured JSON + Markdown postmortem
            mttr = round(time.perf_counter() - t_start, 2)
            postmortem = await call_json(
                "record_incident_postmortem",
                {
                    "build_id": "408",
                    "healed_build_id": healed["build_id"],
                    "snapshot_id": snap_id,
                    "mttr_seconds": mttr,
                },
            )
            print(
                f"[Step 5] Postmortem saved: {postmortem['json_path']} & {postmortem['markdown_path']} "
                f"(MTTR={postmortem['mttr_seconds']}s)"
            )

            state = {
                "tools": tool_names,
                "baseline": baseline,
                "diagnosis": diagnosis,
                "proposal": proposal,
                "healed": healed,
                "postmortem": postmortem,
                "active_view": "healed",
            }
            STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
            return state


if __name__ == "__main__":
    asyncio.run(run_pipe_healer(reset_first=True))
