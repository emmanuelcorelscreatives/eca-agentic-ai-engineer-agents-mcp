#!/usr/bin/env python3
"""PhishLens Automated Phishing & Suspicious URL Investigation Agent (MCP stdio client).
Stage 10, Lesson 38 | Emmanuel Corels Academy.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_phishing_server import ENV_DIR, INBOX_FILE, REPORT_JSON, reset_phish_env

BASE_DIR = Path(__file__).resolve().parent
REPORT_MD = ENV_DIR / "reports" / "phish_investigation_report.md"


def _parse_tool_json(result: Any) -> dict[str, Any]:
    text = result.content[0].text
    return json.loads(text)


async def run_phish_lens(reset: bool = False) -> dict[str, Any]:
    if reset or not INBOX_FILE.exists():
        reset_phish_env()

    batch = json.loads(INBOX_FILE.read_text(encoding="utf-8"))
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(BASE_DIR / "mcp_phishing_server.py")],
        cwd=str(BASE_DIR),
    )

    investigations: list[dict[str, Any]] = []
    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [t.name for t in tools.tools]

            print(f"=== PHISHLENS MCP AGENT :: {batch['batch_id']} ({len(batch['emails'])} emails) ===")
            print(f"Connected MCP Tools ({len(tool_names)}): {', '.join(tool_names)}\n")

            for eml in batch["emails"]:
                eid = eml["email_id"]
                hdr = _parse_tool_json(await session.call_tool("parse_email_headers", {"email_id": eid}))
                urls = _parse_tool_json(await session.call_tool("inspect_suspicious_urls", {"email_id": eid}))
                pay = _parse_tool_json(await session.call_tool("analyze_attachment_payload", {"email_id": eid}))

                reasons = (
                    hdr["findings"]
                    + [f for u in urls["urls"] for f in u["flags"]]
                    + [f for a in pay["attachments"] for f in a["flags"]]
                )
                disp = _parse_tool_json(
                    await session.call_tool(
                        "stage_phishing_disposition",
                        {
                            "email_id": eid,
                            "header_score": hdr["header_risk_score"],
                            "url_score": urls["url_risk_score"],
                            "payload_score": pay["payload_risk_score"],
                            "reasons": reasons,
                        },
                    )
                )

                record = {
                    "email_id": eid,
                    "recipient": eml["recipient"],
                    "subject": eml["subject"],
                    "headers": hdr,
                    "urls": urls,
                    "attachments": pay,
                    "disposition": disp,
                }
                investigations.append(record)

                print(
                    f"[{eid}] {disp['disposition']:23s} | Risk {disp['composite_risk_score']:3d}/100 "
                    f"| SPF={hdr['spf']} DKIM={hdr['dkim']} DMARC={hdr['dmarc']}"
                )
                print(f"            Subject : {eml['subject']}")
                if reasons:
                    print(f"            Signals : {' ; '.join(reasons[:4])}")
                for act in disp["staged_actions"]:
                    print(f"            Action  : {act['action']} -> {act['status']} ({act['scope']})")
                print()

    pending = [
        {"email_id": inv["email_id"], **act}
        for inv in investigations
        for act in inv["disposition"]["staged_actions"]
        if act["status"] == "PENDING_HUMAN_APPROVAL"
    ]
    report = {
        "batch_id": batch["batch_id"],
        "tenant": batch["tenant"],
        "tenant_mailboxes": batch["tenant_mailboxes"],
        "mcp_tools": tool_names,
        "summary": {
            "total_emails": len(investigations),
            "auto_released": sum(1 for i in investigations if i["disposition"]["disposition"] == "AUTO_RELEASED"),
            "auto_quarantined": sum(1 for i in investigations if i["disposition"]["disposition"] == "AUTO_QUARANTINED"),
            "held_for_review": sum(1 for i in investigations if i["disposition"]["disposition"] == "HOLD_FOR_ANALYST_REVIEW"),
            "pending_human_approval": len(pending),
        },
        "investigations": investigations,
        "pending_approvals": pending,
    }

    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")

    md_lines = [
        f"# PhishLens Investigation Report — {batch['batch_id']}",
        f"- Auto-Released: {report['summary']['auto_released']}",
        f"- Auto-Quarantined: {report['summary']['auto_quarantined']}",
        f"- Held for Analyst Review: {report['summary']['held_for_review']}",
        f"- Pending Human Approval (Tenant-Wide): {report['summary']['pending_human_approval']}",
        "",
    ]
    for inv in investigations:
        d = inv["disposition"]
        md_lines.append(f"## {inv['email_id']} — {d['disposition']} ({d['composite_risk_score']}/100)")
        md_lines.append(f"- Subject: {inv['subject']}")
        md_lines.append(f"- Signals: {', '.join(d['reasons'])}")
        md_lines.append("")
    REPORT_MD.write_text("\n".join(md_lines), encoding="utf-8")

    print(
        f"SUMMARY: released={report['summary']['auto_released']} | "
        f"quarantined={report['summary']['auto_quarantined']} | "
        f"analyst_review={report['summary']['held_for_review']} | "
        f"pending_human_approval={report['summary']['pending_human_approval']}"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PhishLens MCP Phishing Investigation Agent")
    parser.add_argument("--reset", action="store_true", help="Reset phish_env before investigating")
    args = parser.parse_args()
    asyncio.run(run_phish_lens(reset=args.reset))


if __name__ == "__main__":
    main()
