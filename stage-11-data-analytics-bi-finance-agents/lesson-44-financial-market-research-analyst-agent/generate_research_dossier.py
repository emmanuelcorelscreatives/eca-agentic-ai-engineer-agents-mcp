#!/usr/bin/env python3
"""Generate realistic multi-source financial dossier for ApexGrid Systems (APXG) Q3 FY2026."""

import hashlib
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"


def write_exhibit(filename: str, payload: dict) -> tuple[Path, str]:
    path = DATA_DIR / filename
    raw = json.dumps(payload, indent=2, sort_keys=True)
    path.write_text(raw, encoding="utf-8")
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return path, digest


def generate_dossier() -> list[dict]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    sec_10q = {
        "exhibit_id": "EX-01",
        "source_type": "SEC_10Q_FILING",
        "authority_rank": 1,
        "title": "ApexGrid Systems Inc. (APXG) Form 10-Q — Q3 FY2026 (Audited GAAP)",
        "filing_date": "2026-10-28",
        "ticker": "APXG",
        "period": "Q3 FY2026",
        "metrics": {
            "q3_revenue_m": "1428.50",
            "prior_year_q3_revenue_m": "1176.69",
            "gaap_gross_margin_pct": "68.40",
            "prior_year_gross_margin_pct": "66.50",
            "operating_income_m": "342.84",
            "operating_margin_pct": "24.00",
            "free_cash_flow_m": "298.15",
            "enterprise_arr_m": "4920.00",
            "net_dollar_retention_pct": "118.50",
            "q4_guidance_low_m": "1465.00",
            "q4_guidance_high_m": "1495.00",
        },
        "risk_factors": [
            {
                "code": "R-04",
                "section": "Item 1A — Risk Factors, p. 19",
                "snippet": "Advanced GPU interconnect packaging relies on a single Taiwan foundry with current 18-week lead times.",
            }
        ],
    }

    earnings_call = {
        "exhibit_id": "EX-02",
        "source_type": "EARNINGS_CALL_TRANSCRIPT",
        "authority_rank": 2,
        "title": "ApexGrid Systems Q3 FY2026 Official Earnings Call Transcript",
        "call_date": "2026-10-28",
        "ticker": "APXG",
        "quotes": [
            {
                "quote_id": "Q-CEO-01",
                "speaker": "Elena Vance, CEO",
                "section": "Prepared Remarks, Line 42",
                "verbatim": "Our enterprise AI fabric crossed 4.92 billion dollars in annual recurring revenue, though packaging lead times keep Q4 upside measured.",
            },
            {
                "quote_id": "Q-CFO-01",
                "speaker": "Marcus Okafor, CFO",
                "section": "Financial Review, Line 89",
                "verbatim": "GAAP gross margin expanded 190 basis points year-over-year to 68.40 percent on custom silicon mix, with disciplined 24.00 percent operating margin.",
            },
        ],
    }

    consensus_feed = {
        "exhibit_id": "EX-03",
        "source_type": "MARKET_CONSENSUS_FEED",
        "authority_rank": 3,
        "title": "StreetPulse Analyst Consensus Feed (Pre-Filing Snapshot)",
        "timestamp_utc": "2026-10-28T14:00:00Z",
        "ticker": "APXG",
        "metrics": {
            "consensus_q3_revenue_m": "1395.00",
            "reported_gross_margin_pct": "71.20",
            "margin_basis_note": "STALE: Non-GAAP adjusted margin mistakenly mapped into GAAP gross margin field.",
            "consensus_price_target_usd": "188.00",
            "analyst_count": 28,
        },
    }

    macro_sector = {
        "exhibit_id": "EX-04",
        "source_type": "MACRO_SECTOR_REPORT",
        "authority_rank": 4,
        "title": "Meridian Research — Q3 2026 Cloud & AI Infrastructure Benchmark",
        "report_date": "2026-10-25",
        "sector": "Enterprise AI Infrastructure",
        "metrics": {
            "sector_median_yoy_growth_pct": "14.20",
            "sector_median_gaap_margin_pct": "61.80",
            "hyperscaler_ai_capex_yoy_pct": "27.50",
            "packaging_bottleneck_risk": "HIGH",
        },
        "summary_snippet": "Enterprise AI infrastructure peers posted 14.20% median YoY revenue growth and 61.80% GAAP gross margin amid HIGH packaging lead-time constraints.",
    }

    exhibits = [
        ("sec_10q_filing.json", sec_10q),
        ("earnings_call_transcript.json", earnings_call),
        ("market_consensus_feed.json", consensus_feed),
        ("macro_sector_report.json", macro_sector),
    ]

    manifest = []
    for fname, data in exhibits:
        path, digest = write_exhibit(fname, data)
        manifest.append({
            "exhibit_id": data["exhibit_id"],
            "file": fname,
            "source_type": data["source_type"],
            "sha256_prefix": digest,
        })
    return manifest


if __name__ == "__main__":
    rows = generate_dossier()
    print("=== MarketBrief Primary Financial Dossier Generated (APXG Q3 FY2026) ===")
    for r in rows:
        print(f"  [{r['exhibit_id']}] {r['file']:<32} | {r['source_type']:<25} | sha256:{r['sha256_prefix']}")
    print(f"Total primary exhibits written: {len(rows)}")
