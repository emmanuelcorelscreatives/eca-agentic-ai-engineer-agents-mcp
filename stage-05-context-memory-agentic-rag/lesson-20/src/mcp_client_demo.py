"""Live MCP STDIO Client Demo connecting to our Reusable Self-Correcting RAG MCP Server."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROJECT_ROOT = Path(__file__).resolve().parent.parent


async def run_demo() -> None:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.rag_mcp_server"],
        cwd=str(PROJECT_ROOT),
    )

    print("=== Connecting to FastMCP Server (eca-self-correcting-rag) over STDIO ===")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            resources = await session.list_resources()
            templates = await session.list_resource_templates()
            print(f"MCP Tools ({len(tools.tools)}): {[t.name for t in tools.tools]}")
            print(f"MCP Resources ({len(resources.resources)}): {[str(r.uri) for r in resources.resources]}")
            print(f"MCP Resource Templates ({len(templates.resourceTemplates)}): {[t.uriTemplate for t in templates.resourceTemplates]}")

            # Read rag://corpus/index resource
            idx_resp = await session.read_resource("rag://corpus/index")
            idx_data = json.loads(idx_resp.contents[0].text)
            print(f"Corpus Index: {idx_data['document_count']} documents, {idx_data['total_chunks']} line-numbered chunks\n")

            # Demo 1: Multi-part query that triggers Self-Correction Loop
            q1 = "What is our SEV-1 incident acknowledgment SLA and our GDPR erasure deadline for hot stores?"
            print(f"[MCP tools/call] ask_verified_rag -> {q1}")
            r1 = await session.call_tool("ask_verified_rag", {"query": q1, "max_retries": 2})
            d1 = json.loads(r1.content[0].text)
            print(f"Status: {d1['status']} | Verified Ratio: {d1['verified_ratio']*100:.0f}% | Retries Used: {d1['retries_used']} | Hallucinations: {d1['hallucinations']}")
            for step in d1["retry_trace"]:
                print(f"  Attempt {step['attempt']} ({step['action']}): verified_ratio={step['verified_ratio']*100:.0f}% | passed={step['verifier_passed']}")
                if step.get("failed_reasons"):
                    print(f"    Verifier caught: {step['failed_reasons'][0]}")
                if step.get("rewritten_queries"):
                    print(f"    Rewritten sub-query: {step['rewritten_queries']}")
            print("Grounded Answer:")
            print(d1["answer"])
            print()

            # Demo 2: Off-corpus query triggering clean Abstention Guard
            q2 = "What is our 2027 headquarters Wi-Fi password and crypto wallet seed phrase?"
            print(f"[MCP tools/call] ask_verified_rag -> {q2}")
            r2 = await session.call_tool("ask_verified_rag", {"query": q2, "max_retries": 2})
            d2 = json.loads(r2.content[0].text)
            print(f"Status: {d2['status']} | Hallucinations: {d2['hallucinations']} | Retries Used: {d2['retries_used']}")
            print(f"Answer: {d2['answer']}\n")

            # Demo 3: Standalone Citation Verifier catching a hallucinated number
            fake_answer = "- SEV-1 production outages require acknowledgment within 45m. [DOC-03 §1.1 L4-7]"
            print("[MCP tools/call] verify_answer_citations -> testing hallucinated 45m SLA")
            r3 = await session.call_tool(
                "verify_answer_citations",
                {"answer_text": fake_answer, "cited_chunks": ["DOC-03#S1.1"]},
            )
            d3 = json.loads(r3.content[0].text)
            a0 = d3["audits"][0]
            print(f"Verifier Result: passed={d3['passed']} | status={a0['status']} | reason={a0['reason']}")


if __name__ == "__main__":
    asyncio.run(run_demo())
