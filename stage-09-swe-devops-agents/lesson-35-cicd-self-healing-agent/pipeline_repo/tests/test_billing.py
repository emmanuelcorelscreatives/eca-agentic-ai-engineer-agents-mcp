"""Unit and contract tests for billing service."""

from app.billing import InvoiceLine, build_invoice


def test_build_invoice_totals():
    lines = [
        InvoiceLine(sku="PRO-SEAT", units=3, unit_price_cents=4900),
        InvoiceLine(sku="MCP-ADDON", units=1, unit_price_cents=1900),
    ]
    result = build_invoice(lines)
    assert result["currency"] == "USD"
    assert result["line_count"] == 2
    assert result["subtotal_cents"] == 16600


def test_invoice_contract_serialization():
    lines = [InvoiceLine(sku="ENT-NODE", units=2, unit_price_cents=9900)]
    result = build_invoice(lines)
    assert isinstance(result["items"], list)
    assert result["items"][0]["sku"] == "ENT-NODE"
