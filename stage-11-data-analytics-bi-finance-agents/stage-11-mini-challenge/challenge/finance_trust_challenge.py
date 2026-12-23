"""Stage 11 Mini-Challenge (Starter): Complete the 4 deterministic finance guardrails."""
from decimal import Decimal
import re

FORBIDDEN_SQL = re.compile(r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|ATTACH)\b", re.IGNORECASE)

def guard_readonly_sql(query: str) -> bool:
    """TODO (L41 QueryVault): Return True ONLY for safe SELECT queries; False if any write/DDL keyword appears."""
    raise NotImplementedError("Implement read-only SQL validation")

def verify_invoice_total(line_items: list[str], tax_rate: str, claimed_total: str) -> bool:
    """TODO (L42 LedgerLens): Use Decimal to verify sum(line_items) * (1 + tax_rate) == claimed_total."""
    raise NotImplementedError("Implement Decimal invoice verification")

def detect_split_structuring(amounts: list[str], threshold: str = "500.00") -> bool:
    """TODO (L43 ReconGuard): Return True if >=2 charges sit under threshold individually but sum >= threshold."""
    raise NotImplementedError("Implement split-transaction structuring check")

def verify_claim_citation(claim: dict, exhibit_hashes: dict[str, str]) -> bool:
    """TODO (L44 MarketBrief): Return True only if citation_id exists, verbatim_evidence is non-empty, and SHA-256 matches."""
    raise NotImplementedError("Implement citation grounding check")
