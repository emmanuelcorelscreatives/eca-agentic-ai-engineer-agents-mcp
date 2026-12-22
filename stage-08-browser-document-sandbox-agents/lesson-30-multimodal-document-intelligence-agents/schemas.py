"""Strict Pydantic v2 schemas and deterministic invoice checksum validation."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pydantic import BaseModel, Field


def _cents(val: float | str | Decimal) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class LineItem(BaseModel):
    sku: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    qty: int = Field(..., ge=1)
    unit_price: float = Field(..., ge=0.0)
    amount: float = Field(..., ge=0.0)


class InvoiceSchema(BaseModel):
    invoice_id: str = Field(..., min_length=3)
    vendor: str = Field(..., min_length=2)
    line_items: list[LineItem] = Field(..., min_length=1)
    subtotal: float = Field(..., ge=0.0)
    tax: float = Field(..., ge=0.0)
    total: float = Field(..., ge=0.0)


class ValidationResult(BaseModel):
    invoice_id: str
    vendor: str
    item_count: int
    passed: bool
    computed_subtotal: float
    reported_subtotal: float
    computed_total: float
    reported_total: float
    discrepancy_usd: float
    errors: list[str]


def verify_invoice_math(invoice: InvoiceSchema) -> ValidationResult:
    """Deterministically verify line-item math and subtotal + tax == total."""
    errors: list[str] = []
    sum_items = Decimal("0.00")

    for idx, item in enumerate(invoice.line_items, start=1):
        expected_line = _cents(Decimal(item.qty) * _cents(item.unit_price))
        actual_line = _cents(item.amount)
        if expected_line != actual_line:
            errors.append(
                f"Line {idx} ({item.sku}): qty*unit_price={expected_line} != amount={actual_line}"
            )
        sum_items += actual_line

    rep_sub = _cents(invoice.subtotal)
    rep_tax = _cents(invoice.tax)
    rep_tot = _cents(invoice.total)
    comp_tot = _cents(sum_items + rep_tax)

    if sum_items != rep_sub:
        errors.append(
            f"Subtotal mismatch: sum(line_items)=${sum_items} != reported_subtotal=${rep_sub}"
        )

    discrepancy = _cents(rep_tot - comp_tot)
    if discrepancy != Decimal("0.00"):
        errors.append(
            f"Total checksum mismatch: subtotal+tax=${comp_tot} != reported_total=${rep_tot} (diff=${discrepancy})"
        )

    return ValidationResult(
        invoice_id=invoice.invoice_id,
        vendor=invoice.vendor,
        item_count=len(invoice.line_items),
        passed=len(errors) == 0,
        computed_subtotal=float(sum_items),
        reported_subtotal=float(rep_sub),
        computed_total=float(comp_tot),
        reported_total=float(rep_tot),
        discrepancy_usd=float(discrepancy),
        errors=errors,
    )
