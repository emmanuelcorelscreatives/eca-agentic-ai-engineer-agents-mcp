"""Tiered invoice calculator for the CodeMedic target microservice."""

from dataclasses import dataclass


@dataclass(frozen=True)
class InvoiceSummary:
    subtotal: float
    discount: float
    tax: float
    total: float


def calculate_invoice(
    subtotal: float,
    tier: str = "standard",
    tax_rate: float = 0.08,
) -> InvoiceSummary:
    """Calculate discount, tax, and rounded total for a customer invoice."""
    if subtotal <= 0.0:
        return InvoiceSummary(subtotal=0.0, discount=0.0, tax=0.0, total=0.0)

    discount_rate = 0.0
    # BUG: pro tier boundary uses > 500 instead of >= 500, and tax uses pre-discount subtotal
    if tier == "pro" and subtotal > 500.0:
        discount_rate = 0.10
    elif tier == "enterprise" and subtotal >= 1000.0:
        discount_rate = 0.20

    discount = round(subtotal * discount_rate, 2)
    discounted_subtotal = round(subtotal - discount, 2)
    tax = round(subtotal * tax_rate, 2)
    total = round(discounted_subtotal + tax, 2)

    return InvoiceSummary(
        subtotal=round(subtotal, 2),
        discount=discount,
        tax=tax,
        total=total,
    )
