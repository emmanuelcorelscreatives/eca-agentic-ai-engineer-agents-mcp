"""Stage 11 Mini-Challenge (Reference Solution): Deterministic Finance & Analytics Trust Pipeline."""
from decimal import Decimal, ROUND_HALF_UP
import re

FORBIDDEN_SQL = re.compile(r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|ATTACH)\b", re.IGNORECASE)

def guard_readonly_sql(query: str) -> bool:
    stripped = query.strip()
    if not stripped.upper().startswith("SELECT"):
        return False
    return FORBIDDEN_SQL.search(stripped) is None

def verify_invoice_total(line_items: list[str], tax_rate: str, claimed_total: str) -> bool:
    subtotal = sum((Decimal(x) for x in line_items), Decimal("0.00"))
    expected = (subtotal * (Decimal("1.00") + Decimal(tax_rate))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return expected == Decimal(claimed_total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def detect_split_structuring(amounts: list[str], threshold: str = "500.00") -> bool:
    limit = Decimal(threshold)
    under = [Decimal(a) for a in amounts if Decimal(a) < limit]
    return len(under) >= 2 and sum(under, Decimal("0.00")) >= limit

def verify_claim_citation(claim: dict, exhibit_hashes: dict[str, str]) -> bool:
    ex_id = claim.get("citation_id")
    if not ex_id or ex_id not in exhibit_hashes:
        return False
    if not str(claim.get("verbatim_evidence", "")).strip():
        return False
    return claim.get("exhibit_sha256") == exhibit_hashes[ex_id]
