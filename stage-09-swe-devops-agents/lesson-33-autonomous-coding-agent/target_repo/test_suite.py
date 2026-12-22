"""Unit tests for the CodeMedic target billing and rate-limiter microservice."""

from billing import calculate_invoice
from rate_limiter import SlidingWindowLimiter


def test_basic_rate_limit_allows_within_quota():
    limiter = SlidingWindowLimiter(max_requests=3, window_seconds=60.0)
    assert limiter.allow("client-a", 100.0) is True
    assert limiter.allow("client-a", 110.0) is True
    assert limiter.allow("client-a", 120.0) is True


def test_rate_limit_blocks_exact_boundary():
    limiter = SlidingWindowLimiter(max_requests=3, window_seconds=60.0)
    assert limiter.allow("client-b", 100.0) is True
    assert limiter.allow("client-b", 105.0) is True
    assert limiter.allow("client-b", 110.0) is True
    # Fourth call inside the 60-second window must be rejected
    assert limiter.allow("client-b", 115.0) is False


def test_rate_limit_resets_after_window():
    limiter = SlidingWindowLimiter(max_requests=2, window_seconds=30.0)
    assert limiter.allow("client-c", 10.0) is True
    assert limiter.allow("client-c", 20.0) is True
    assert limiter.allow("client-c", 45.0) is True


def test_standard_tier_invoice():
    inv = calculate_invoice(subtotal=200.0, tier="standard", tax_rate=0.08)
    assert inv.discount == 0.0
    assert inv.tax == 16.0
    assert inv.total == 216.0


def test_pro_tier_boundary_invoice():
    # Exactly $500.00 pro tier must receive 10% discount ($50.00), then 8% tax on $450.00 ($36.00)
    inv = calculate_invoice(subtotal=500.0, tier="pro", tax_rate=0.08)
    assert inv.discount == 50.0
    assert inv.tax == 36.0
    assert inv.total == 486.0


def test_zero_subtotal_invoice():
    inv = calculate_invoice(subtotal=0.0, tier="pro", tax_rate=0.08)
    assert inv.total == 0.0
