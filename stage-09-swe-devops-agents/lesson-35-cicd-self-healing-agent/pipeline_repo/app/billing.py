"""Billing calculation service requiring Pydantic v2 and BILLING_CURRENCY env."""

import os
from pydantic import BaseModel, ConfigDict


class InvoiceLine(BaseModel):
    model_config = ConfigDict(frozen=True)
    sku: str
    units: int
    unit_price_cents: int


def build_invoice(lines: list[InvoiceLine]) -> dict:
    currency = os.environ["BILLING_CURRENCY"]
    subtotal = sum(item.units * item.unit_price_cents for item in lines)
    return {
        "currency": currency,
        "line_count": len(lines),
        "subtotal_cents": subtotal,
        "items": [item.model_dump() for item in lines],
    }
