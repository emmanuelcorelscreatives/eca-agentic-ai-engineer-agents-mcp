#!/usr/bin/env python3
"""ThreatPulse Autonomous SOC Triage Agent (MCP stdio client)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_threat_intel_server import reset_soc_env

BASE_DIR = Path(__file__).resolve().parent


async def run_triage(batch_id: str = "BATCH-407", do_reset: bool = False) -> dict:
    if do_reset:
        reset_soc_env()

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(BASE_DIR / "mcp_threat_intel_server.py")],
        cwd=str(BASE_DIR),
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [t.name for t in tools.tools]
            print(f"[MCP] Connected to ThreatPulse server ({len(tool_names)} tools): {', '.join(tool_names)}")

            norm_res = await session.call_tool("normalize_and_extract_iocs", {"batch_id": batch_id})
            norm_data = json.loads(norm_res.content[0].text)
            print(f"[STEP 1] Normalized {norm_data['count']} IOCs for host {norm_data['affected_host']}")

            enriched = []
            for item in norm_data["iocs"]:
                enr_res = await session.call_tool(
                    "enrich_ioc_multifeed",
                    {"indicator": item["indicator"], "ioc_type": item["ioc_type"]},
                )
                enr = json.loads(enr_res.content[0].text)
                enriched.append(enr)
                tag = "ALLOWLISTED CDN" if enr["allowlisted"] else (enr["campaign_id"] or "UNLINKED")
                print(
                    f"  - {enr['indicator']:32s} | {enr['ioc_type']:6s} | score={enr['risk_score']:3d}/100 "
                    f"| {enr['verdict']} ({tag})"
                )

            corr_res = await session.call_tool(
                "correlate_threat_campaign",
                {"enriched_indicators_json": json.dumps(enriched)},
            )
            corr_data = json.loads(corr_res.content[0].text)
            for camp in corr_data["campaigns"]:
                print(
                    f"[STEP 3] Campaign {camp['campaign_id']}: {len(camp['indicators'])} linked IOCs | "
                    f"MITRE ATT&CK: {', '.join(camp['mitre_attack'])}"
                )

            resp_res = await session.call_tool(
                "stage_soc_response",
                {
                    "batch_id": batch_id,
                    "enriched_indicators_json": json.dumps(enriched),
                    "campaign_summary_json": json.dumps(corr_data),
                },
            )
            resp_data = json.loads(resp_res.content[0].text)
            print("[STEP 4] Staged SOC Response Actions:")
            for act in resp_data["response_actions"]:
                print(f"  * {act['indicator']:32s} -> {act['action']:20s} [{act['status']}]")

            m = resp_data["metrics"]
            print(
                f"[DONE] Triaged={m['total_iocs']} | Critical={m['critical_escalated']} | "
                f"Suppressed FP={m['false_positives_suppressed']} | "
                f"Firewall Pending Approval={m['firewall_blocks_pending_approval']}"
            )
            return resp_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ThreatPulse SOC Triage Agent over MCP stdio")
    parser.add_argument("--batch", default="BATCH-407")
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    asyncio.run(run_triage(batch_id=args.batch, do_reset=args.reset))


if __name__ == "__main__":
    main()
