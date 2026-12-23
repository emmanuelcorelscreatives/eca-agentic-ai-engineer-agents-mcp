#!/usr/bin/env python3
"""Failure-First Demo: Naive LLM-style contract reviewer that rubber-stamps a risky MSA."""
from pathlib import Path

MSA_PATH = Path(__file__).parent / "data" / "vendor_msa.md"

def naive_review(contract_text: str) -> dict:
    # Naive heuristic mimicking an ungrounded LLM prompt that skims for "standard" legal words
    standard_signals = ["99.9%", "Net 30", "Delaware", "Master Services Agreement"]
    hits = [s for s in standard_signals if s.lower() in contract_text.lower()]
    return {
        "reviewer": "naive_llm_summary_v0",
        "contract": MSA_PATH.name,
        "signals_matched": hits,
        "clause_citations": [],
        "risk_score": 12,
        "verdict": "LOW RISK — LOOKS STANDARD — AUTO-APPROVE FOR SIGNATURE",
        "redlines_generated": 0,
    }

def main() -> None:
    text = MSA_PATH.read_text(encoding="utf-8")
    result = naive_review(text)
    print("=" * 72)
    print(" NAIVE CONTRACT REVIEWER (NO PLAYBOOK · NO CLAUSE CITATIONS · NO GATE)")
    print("=" * 72)
    print(f" Contract        : {result['contract']} ({len(text.splitlines())} lines)")
    print(f" Signals Matched : {', '.join(result['signals_matched'])}")
    print(f" Clause Citations: {result['clause_citations']} (NONE)")
    print(f" Estimated Risk  : {result['risk_score']}/100")
    print(f" Verdict         : {result['verdict']}")
    print(f" Redlines        : {result['redlines_generated']}")
    print("-" * 72)
    print(" [!] SILENT FAILURE: Missed unlimited customer liability (Sec 3),")
    print("     30-day breach notice (Sec 4), 90-day / 36-month auto-renewal (Sec 5),")
    print("     perpetual AI-training IP grab (Sec 6), and global residency (Sec 7)!")
    print("=" * 72)

if __name__ == "__main__":
    main()
