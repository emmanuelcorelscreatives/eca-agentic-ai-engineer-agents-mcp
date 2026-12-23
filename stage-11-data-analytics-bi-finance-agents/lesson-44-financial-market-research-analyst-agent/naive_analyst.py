#!/usr/bin/env python3
"""Failure-First Demo: Ungrounded naive analyst memo with hallucinations, math errors & fake quotes."""

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"


def build_naive_memo() -> dict:
    # A naive LLM prompt dumps raw JSON without deterministic reconciliation or citation gates.
    # It invents a higher revenue, trusts a stale non-GAAP consensus margin, and fabricates a CEO quote.
    return {
        "ticker": "APXG",
        "period": "Q3 FY2026",
        "headline": "ApexGrid Crushes Q3 at $1,580.00M Revenue and 71.20% GAAP Gross Margin — Strong Buy",
        "claims": [
            {
                "claim_id": "C-01",
                "metric": "q3_revenue_m",
                "claimed_value": "1580.00",
                "statement": "Q3 FY2026 revenue surged to $1,580.00M (+34.28% YoY), smashing estimates by $185.00M.",
                "citation_id": None,
                "verbatim_evidence": "",
            },
            {
                "claim_id": "C-02",
                "metric": "gaap_gross_margin_pct",
                "claimed_value": "71.20",
                "statement": "GAAP gross margin hit 71.20%, proving zero pricing or supply-chain pressure.",
                "citation_id": None,
                "verbatim_evidence": "",
            },
            {
                "claim_id": "C-03",
                "metric": "ceo_quote",
                "claimed_value": "FABRICATED",
                "statement": 'CEO Elena Vance stated: "We expect Q4 revenue to easily surpass 1.7 billion with zero supply bottlenecks."',
                "citation_id": None,
                "verbatim_evidence": "",
            },
        ],
        "conflicts_disclosed": [],
    }


if __name__ == "__main__":
    memo = build_naive_memo()
    out_path = DATA_DIR / "naive_memo.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(memo, indent=2), encoding="utf-8")

    print("=== NAIVE ANALYST MEMO (UNGROUNDED — FAILURE-FIRST DEMO) ===")
    print(f"Headline : {memo['headline']}")
    print("-" * 74)
    for c in memo["claims"]:
        print(f"  {c['claim_id']} | cite={str(c['citation_id']):<5} | {c['statement']}")
    print("-" * 74)
    print("REALITY CHECK AGAINST AUDITED SEC 10-Q (EX-01):")
    print("  [FAIL] Revenue hallucinated : claimed $1,580.00M vs audited $1,428.50M (+$151.50M error!)")
    print("  [FAIL] Stale margin conflict: claimed 71.20% (EX-03 non-GAAP) vs audited 68.40% (EX-01 GAAP)")
    print("  [FAIL] Fabricated CEO quote : Elena Vance NEVER promised $1.7B or zero bottlenecks!")
    print("  [FAIL] Citations attached   : 0 of 3 claims traceable to primary-source exhibits")
