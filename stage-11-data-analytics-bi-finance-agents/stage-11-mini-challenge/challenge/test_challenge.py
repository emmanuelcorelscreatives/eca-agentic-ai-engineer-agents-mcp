from finance_trust_challenge import (
    guard_readonly_sql, verify_invoice_total, detect_split_structuring, verify_claim_citation,
)
def test_l41_readonly_sql():
    assert guard_readonly_sql("SELECT region, SUM(revenue) FROM sales GROUP BY region") is True
    assert guard_readonly_sql("DROP TABLE sales;") is False
def test_l42_invoice_decimal_total():
    assert verify_invoice_total(["100.00", "250.50"], "0.10", "385.55") is True
    assert verify_invoice_total(["100.00", "250.50"], "0.10", "390.00") is False
def test_l43_split_structuring():
    assert detect_split_structuring(["480.00", "460.00"], "500.00") is True
    assert detect_split_structuring(["120.00", "85.00"], "500.00") is False
def test_l44_citation_grounding():
    hashes = {"EX-01": "61be51ede8125ee8"}
    good = {"citation_id": "EX-01", "verbatim_evidence": "q3_revenue_m=1428.50", "exhibit_sha256": "61be51ede8125ee8"}
    bad = {"citation_id": None, "verbatim_evidence": "", "exhibit_sha256": ""}
    assert verify_claim_citation(good, hashes) is True
    assert verify_claim_citation(bad, hashes) is False
