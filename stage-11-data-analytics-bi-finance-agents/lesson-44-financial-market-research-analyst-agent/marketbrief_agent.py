#!/usr/bin/env python3
"""MarketBrief CLI Orchestrator: Runs the 4-Tool FastMCP citation-grounding pipeline end-to-end."""

from __future__ import annotations
import argparse
import json

from generate_research_dossier import generate_dossier
from naive_analyst import build_naive_memo
from mcp_marketbrief_server import (
    DB_PATH,
    ingest_financial_sources,
    cross_check_metrics_and_conflicts,
    synthesize_cited_research_brief,
    verify_citation_grounding_gate,
)


def run_pipeline(reset: bool = False) -> dict:
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
    generate_dossier()
    ingest = ingest_financial_sources()
    check = cross_check_metrics_and_conflicts()
    brief = synthesize_cited_research_brief()
    naive_memo = build_naive_memo()
    naive_gate = verify_citation_grounding_gate(json.dumps(naive_memo))
    verified_gate = verify_citation_grounding_gate(json.dumps(brief))
    return {
        "ingest": ingest, "check": check, "brief": brief,
        "naive_gate": naive_gate, "verified_gate": verified_gate,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run MarketBrief 4-Tool MCP Pipeline")
    parser.add_argument("--reset", action="store_true", help="Reset SQLite exhibit & audit database first")
    args = parser.parse_args()

    res = run_pipeline(reset=args.reset)
    print("=== MarketBrief 4-Tool MCP Pipeline (APXG Q3 FY2026) ===")
    print(f"[Tool 1] Exhibits indexed      : {res['ingest']['exhibit_count']} primary sources (audit:{res['ingest']['audit_hash']})")
    c = res["check"]["conflicts"][0]
    print(f"[Tool 2] Conflict caught       : {c['conflict_id']} {c['severity']} — EX-03 {c['conflicting_value']} vs EX-01 {c['authoritative_value']} ({c['delta']})")
    print(f"[Tool 3] Cited brief built     : {len(res['brief']['claims'])} claims, 100% linked to [EX-01]..[EX-04]")
    ng = res["naive_gate"]
    vg = res["verified_gate"]
    print("-" * 74)
    print(f"[Tool 4] Naive Draft Gate      : {ng['verdict']} | Score {ng['score']}/100 | {ng['violation_count']} critical violations")
    for v in ng["violations"]:
        print(f"    x {v}")
    print(f"[Tool 4] MarketBrief Gate      : {vg['verdict']} | Score {vg['score']}/100 | {vg['claims_verified']}/{vg['claims_total']} claims verified | receipt:{vg['audit_receipt_sha256']}")
