"""LogChronicle MCP Client Agent: orchestrates all 4 SIEM & Firewall MCP tools over stdio."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

LAB_DIR = Path(__file__).parent
DATA_DIR = LAB_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
REPORT_FILE = DATA_DIR / "incident_report.json"
AUDIT_FILE = DATA_DIR / "audit_log.json"


async def run_investigation(reset: bool = False) -> dict:
    if reset:
        for f in (REPORT_FILE, AUDIT_FILE):
            if f.exists():
                f.unlink()

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(LAB_DIR / "mcp_siem_server.py")],
        cwd=str(LAB_DIR),
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [t.name for t in tools.tools]

            siem_res = await session.call_tool(
                "query_siem_alerts",
                {"principal_or_ip": "svc_backup_ops", "exclude_authorized_scanners": True},
            )
            siem_data = json.loads(siem_res.content[0].text)

            fw_res = await session.call_tool(
                "correlate_firewall_flows",
                {"host_ip": "10.20.9.50", "min_bytes_out_mb": 0.2},
            )
            fw_data = json.loads(fw_res.content[0].text)

            tl_res = await session.call_tool(
                "reconstruct_incident_timeline",
                {"incident_id": "INC-2026-0839", "seed_principal": "svc_backup_ops"},
            )
            timeline_data = json.loads(tl_res.content[0].text)

            act_res = await session.call_tool(
                "stage_containment_actions",
                {
                    "incident_id": timeline_data["incident_id"],
                    "risk_score": timeline_data["risk_score"],
                    "compromised_host": timeline_data["compromised_host"],
                    "compromised_account": timeline_data["seed_principal"],
                    "c2_ip": timeline_data["c2_ip"],
                },
            )
            containment_data = json.loads(act_res.content[0].text)

    report = {
        "incident_id": timeline_data["incident_id"],
        "mcp_tools_discovered": tool_names,
        "siem_query": siem_data,
        "firewall_correlation": fw_data,
        "timeline_analysis": timeline_data,
        "containment": containment_data,
    }
    REPORT_FILE.write_text(json.dumps(report, indent=2))
    return report


def main() -> None:
    reset = "--reset" in sys.argv
    report = asyncio.run(run_investigation(reset=reset))
    tl = report["timeline_analysis"]
    ct = report["containment"]

    print("=== LOGCHRONICLE MCP INCIDENT TIMELINE CORRELATION AGENT ===")
    print(f"MCP Tools Connected ({len(report['mcp_tools_discovered'])}): {', '.join(report['mcp_tools_discovered'])}")
    print(f"Incident: {tl['incident_id']} | Verdict: {tl['verdict']} | Risk Score: {tl['risk_score']}/100")
    print(f"Window Events: {report['siem_query']['total_window_events']:,} -> Correlated Hops: {tl['correlated_hops']} | Dwell Time: {tl['dwell_time']}")
    print(f"Exfiltrated Volume: {tl['exfiltrated_https_mb']} MB HTTPS (+ 0.3 MB DNS tunnel) -> C2 {tl['c2_ip']} ({tl['c2_domain']})")
    print("-" * 76)
    print("CORRELATED KILL-CHAIN TIMELINE:")
    for hop in tl["timeline"]:
        print(f"  Hop {hop['hop']} [{hop['timestamp'][11:19]} UTC] {hop['mitre_tactic']} ({hop['event_id']}): {hop['src_ip']} -> {hop['dst_ip']}:{hop['dst_port']}")
    print("-" * 76)
    print(f"POLICY-GATED CONTAINMENT ({ct['auto_executed_count']} AUTO_EXECUTED | {ct['pending_approval_count']} PENDING_HUMAN_APPROVAL):")
    for act in ct["actions"]:
        print(f"  [{act['status']}] {act['action_id']}: {act['title']} (Blast: {act['blast_radius']})")


if __name__ == "__main__":
    main()
