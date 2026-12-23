#!/usr/bin/env python3
"""LedgerLens 4-Tool FastMCP Server: PDF Extraction -> Decimal Validation -> Double-Entry Ledger."""

from __future__ import annotations

import hashlib
import re
import sqlite3
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pypdf import PdfReader

BASE = Path(__file__).parent
SAMPLES_DIR = BASE / "samples"
DATA_DIR = BASE / "data"
LEDGER_DB = DATA_DIR / "ledger.db"

ALLOWED_CURRENCIES = {"USD", "EUR", "GBP"}
CATEGORY_ACCOUNT_MAP = {
    "Cloud Infrastructure": ("5100", "Cloud Infrastructure Expense"),
    "Business Travel": ("5200", "Business Travel Expense"),
    "Software Subscriptions": ("5300", "Software Subscriptions Expense"),
}

mcp = FastMCP("LedgerLens")


class LineItem(BaseModel):
    model_config = ConfigDict(strict=False)
    description: str = Field(min_length=2)
    amount: Decimal


class FinancialDocumentSchema(BaseModel):
    model_config = ConfigDict(strict=False)
    document_type: str
    vendor_name: str = Field(min_length=2)
    invoice_number: str = Field(min_length=3)
    document_date: date
    currency: str
    expense_category: str
    line_items: list[LineItem] = Field(min_length=1)
    subtotal: Decimal
    tax_amount: Decimal
    stated_total: Decimal


def init_ledger_db(db_path: Path = LEDGER_DB) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS processed_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_file TEXT NOT NULL,
            sha256_hash TEXT NOT NULL,
            vendor_name TEXT NOT NULL,
            invoice_number TEXT NOT NULL,
            document_date TEXT NOT NULL,
            currency TEXT NOT NULL,
            stated_total TEXT NOT NULL,
            status TEXT NOT NULL,
            reason TEXT NOT NULL,
            processed_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entry_ref TEXT NOT NULL,
            source_file TEXT NOT NULL,
            account_code TEXT NOT NULL,
            account_name TEXT NOT NULL,
            debit TEXT NOT NULL,
            credit TEXT NOT NULL,
            posted_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS quarantine_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_file TEXT NOT NULL,
            sha256_hash TEXT NOT NULL,
            vendor_name TEXT NOT NULL,
            invoice_number TEXT NOT NULL,
            stated_total TEXT NOT NULL,
            computed_total TEXT NOT NULL,
            discrepancy TEXT NOT NULL,
            reason TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_time TEXT NOT NULL,
            tool_name TEXT NOT NULL,
            source_file TEXT NOT NULL,
            sha256_prefix TEXT NOT NULL,
            outcome TEXT NOT NULL,
            detail TEXT NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()


def reset_ledger_db(db_path: Path = LEDGER_DB) -> None:
    if db_path.exists():
        db_path.unlink()
    init_ledger_db(db_path)


def _log_audit(conn: sqlite3.Connection, tool_name: str, source_file: str, sha256_hash: str, outcome: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO audit_log (event_time, tool_name, source_file, sha256_prefix, outcome, detail) VALUES (?, ?, ?, ?, ?, ?)",
        (datetime.now(timezone.utc).isoformat(timespec="seconds"), tool_name, source_file, sha256_hash[:12], outcome, detail),
    )


def _extract_field(text: str, key: str) -> str:
    m = re.search(rf"^{key}:\s*(.+)$", text, flags=re.MULTILINE)
    if not m:
        raise ValueError(f"Missing required field: {key}")
    return m.group(1).strip()


@mcp.tool()
def extract_pdf_document(filename: str) -> dict[str, Any]:
    """Tool 1: Read a real PDF from samples/, compute its SHA-256 fingerprint, and extract raw structured fields."""
    safe_name = Path(filename).name
    pdf_path = SAMPLES_DIR / safe_name
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found in samples/: {safe_name}")

    raw_bytes = pdf_path.read_bytes()
    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    reader = PdfReader(str(pdf_path))
    full_text = "\n".join(page.extract_text() or "" for page in reader.pages)

    line_items = []
    for match in re.finditer(r"^ITEM\s*\|\s*(.+?)\s*\|\s*([0-9]+\.[0-9]{2})$", full_text, flags=re.MULTILINE):
        line_items.append({"description": match.group(1).strip(), "amount": match.group(2).strip()})

    return {
        "source_file": safe_name,
        "sha256_hash": sha256_hash,
        "page_count": len(reader.pages),
        "document_type": _extract_field(full_text, "DOCUMENT_TYPE"),
        "vendor_name": _extract_field(full_text, "VENDOR_NAME"),
        "invoice_number": _extract_field(full_text, "INVOICE_NUMBER"),
        "document_date": _extract_field(full_text, "DOCUMENT_DATE"),
        "currency": _extract_field(full_text, "CURRENCY"),
        "expense_category": _extract_field(full_text, "EXPENSE_CATEGORY"),
        "line_items": line_items,
        "subtotal": _extract_field(full_text, "SUBTOTAL"),
        "tax_amount": _extract_field(full_text, "TAX_AMOUNT"),
        "stated_total": _extract_field(full_text, "STATED_TOTAL"),
    }


@mcp.tool()
def validate_financial_schema(extracted: dict[str, Any]) -> dict[str, Any]:
    """Tool 2: Enforce strict Pydantic Decimal schema and deterministic arithmetic reconciliation."""
    errors: list[str] = []
    try:
        doc = FinancialDocumentSchema(
            document_type=extracted["document_type"],
            vendor_name=extracted["vendor_name"],
            invoice_number=extracted["invoice_number"],
            document_date=extracted["document_date"],
            currency=extracted["currency"],
            expense_category=extracted["expense_category"],
            line_items=extracted["line_items"],
            subtotal=Decimal(str(extracted["subtotal"])),
            tax_amount=Decimal(str(extracted["tax_amount"])),
            stated_total=Decimal(str(extracted["stated_total"])),
        )
    except (ValidationError, InvalidOperation, KeyError) as exc:
        return {"valid": False, "errors": [f"Schema error: {exc}"], "computed_subtotal": "0.00", "computed_total": "0.00", "discrepancy": "0.00"}

    if doc.currency not in ALLOWED_CURRENCIES:
        errors.append(f"Unsupported currency: {doc.currency}")

    computed_subtotal = sum((item.amount for item in doc.line_items), Decimal("0.00"))
    computed_total = computed_subtotal + doc.tax_amount
    discrepancy = doc.stated_total - computed_total

    if computed_subtotal != doc.subtotal:
        errors.append(f"Line-item sum {computed_subtotal:.2f} != stated subtotal {doc.subtotal:.2f}")
    if computed_total != doc.stated_total:
        errors.append(
            f"Math mismatch: computed total ${computed_total:.2f} (subtotal ${computed_subtotal:.2f} + tax ${doc.tax_amount:.2f}) != stated total ${doc.stated_total:.2f} (delta ${discrepancy:+.2f})"
        )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "source_file": extracted.get("source_file", ""),
        "sha256_hash": extracted.get("sha256_hash", ""),
        "document_type": doc.document_type,
        "vendor_name": doc.vendor_name,
        "invoice_number": doc.invoice_number,
        "document_date": doc.document_date.isoformat(),
        "currency": doc.currency,
        "expense_category": doc.expense_category,
        "line_item_count": len(doc.line_items),
        "subtotal": f"{doc.subtotal:.2f}",
        "tax_amount": f"{doc.tax_amount:.2f}",
        "stated_total": f"{doc.stated_total:.2f}",
        "computed_subtotal": f"{computed_subtotal:.2f}",
        "computed_total": f"{computed_total:.2f}",
        "discrepancy": f"{discrepancy:+.2f}",
    }


@mcp.tool()
def check_duplicate_and_post_ledger(validation_result: dict[str, Any]) -> dict[str, Any]:
    """Tool 3: Enforce idempotency, quarantine math anomalies, or post balanced double-entry rows."""
    init_ledger_db()
    source_file = validation_result["source_file"]
    sha256_hash = validation_result["sha256_hash"]
    vendor_name = validation_result["vendor_name"]
    invoice_number = validation_result["invoice_number"]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    conn = sqlite3.connect(LEDGER_DB)
    try:
        existing = conn.execute(
            """
            SELECT source_file, status FROM processed_documents
            WHERE (vendor_name = ? AND invoice_number = ? AND status = 'POSTED_TO_LEDGER')
               OR (sha256_hash = ? AND status = 'POSTED_TO_LEDGER')
            LIMIT 1
            """,
            (vendor_name, invoice_number, sha256_hash),
        ).fetchone()

        if existing:
            reason = f"Duplicate invoice ({vendor_name} / {invoice_number}) already posted via {existing[0]}"
            conn.execute(
                "INSERT INTO processed_documents (source_file, sha256_hash, vendor_name, invoice_number, document_date, currency, stated_total, status, reason, processed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (source_file, sha256_hash, vendor_name, invoice_number, validation_result["document_date"], validation_result["currency"], validation_result["stated_total"], "DUPLICATE_BLOCKED", reason, now),
            )
            _log_audit(conn, "check_duplicate_and_post_ledger", source_file, sha256_hash, "DUPLICATE_BLOCKED", reason)
            conn.commit()
            return {"status": "DUPLICATE_BLOCKED", "source_file": source_file, "invoice_number": invoice_number, "reason": reason}

        if not validation_result["valid"]:
            reason = "; ".join(validation_result["errors"])
            conn.execute(
                "INSERT INTO quarantine_queue (source_file, sha256_hash, vendor_name, invoice_number, stated_total, computed_total, discrepancy, reason, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (source_file, sha256_hash, vendor_name, invoice_number, validation_result["stated_total"], validation_result["computed_total"], validation_result["discrepancy"], reason, now),
            )
            conn.execute(
                "INSERT INTO processed_documents (source_file, sha256_hash, vendor_name, invoice_number, document_date, currency, stated_total, status, reason, processed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (source_file, sha256_hash, vendor_name, invoice_number, validation_result["document_date"], validation_result["currency"], validation_result["stated_total"], "QUARANTINE_REVIEW", reason, now),
            )
            _log_audit(conn, "check_duplicate_and_post_ledger", source_file, sha256_hash, "QUARANTINE_REVIEW", reason)
            conn.commit()
            return {"status": "QUARANTINE_REVIEW", "source_file": source_file, "invoice_number": invoice_number, "discrepancy": validation_result["discrepancy"], "reason": reason}

        subtotal = Decimal(validation_result["subtotal"])
        tax_amount = Decimal(validation_result["tax_amount"])
        total = Decimal(validation_result["stated_total"])
        acct_code, acct_name = CATEGORY_ACCOUNT_MAP.get(validation_result["expense_category"], ("5900", "General Operating Expense"))

        lines = [
            (invoice_number, source_file, acct_code, acct_name, f"{subtotal:.2f}", "0.00", now),
            (invoice_number, source_file, "1410", "Input Sales Tax Receivable", f"{tax_amount:.2f}", "0.00", now),
            (invoice_number, source_file, "2000", "Accounts Payable", "0.00", f"{total:.2f}", now),
        ]
        conn.executemany(
            "INSERT INTO journal_entries (entry_ref, source_file, account_code, account_name, debit, credit, posted_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            lines,
        )
        reason = f"Balanced 3-line double-entry journal posted (DR ${total:.2f} = CR ${total:.2f})"
        conn.execute(
            "INSERT INTO processed_documents (source_file, sha256_hash, vendor_name, invoice_number, document_date, currency, stated_total, status, reason, processed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (source_file, sha256_hash, vendor_name, invoice_number, validation_result["document_date"], validation_result["currency"], validation_result["stated_total"], "POSTED_TO_LEDGER", reason, now),
        )
        _log_audit(conn, "check_duplicate_and_post_ledger", source_file, sha256_hash, "POSTED_TO_LEDGER", reason)
        conn.commit()
        return {
            "status": "POSTED_TO_LEDGER",
            "source_file": source_file,
            "invoice_number": invoice_number,
            "debit_total": f"{total:.2f}",
            "credit_total": f"{total:.2f}",
            "reason": reason,
        }
    finally:
        conn.close()


@mcp.tool()
def generate_trial_balance_report() -> dict[str, Any]:
    """Tool 4: Compute exact Decimal trial balance, account totals, and quarantine/duplicate metrics."""
    init_ledger_db()
    conn = sqlite3.connect(LEDGER_DB)
    try:
        rows = conn.execute("SELECT account_code, account_name, debit, credit FROM journal_entries ORDER BY account_code, id").fetchall()
        accounts: dict[str, dict[str, Any]] = {}
        total_debits = Decimal("0.00")
        total_credits = Decimal("0.00")

        for code, name, dr_s, cr_s in rows:
            dr = Decimal(dr_s)
            cr = Decimal(cr_s)
            total_debits += dr
            total_credits += cr
            if code not in accounts:
                accounts[code] = {"account_code": code, "account_name": name, "debit": Decimal("0.00"), "credit": Decimal("0.00")}
            accounts[code]["debit"] += dr
            accounts[code]["credit"] += cr

        account_list = [
            {
                "account_code": a["account_code"],
                "account_name": a["account_name"],
                "debit": f"{a['debit']:.2f}",
                "credit": f"{a['credit']:.2f}",
            }
            for a in sorted(accounts.values(), key=lambda x: x["account_code"])
        ]

        counts = dict(conn.execute("SELECT status, COUNT(*) FROM processed_documents GROUP BY status").fetchall())
        return {
            "total_debits": f"{total_debits:.2f}",
            "total_credits": f"{total_credits:.2f}",
            "difference": f"{(total_debits - total_credits):.2f}",
            "is_balanced": total_debits == total_credits,
            "posted_count": counts.get("POSTED_TO_LEDGER", 0),
            "duplicate_blocked_count": counts.get("DUPLICATE_BLOCKED", 0),
            "quarantined_count": counts.get("QUARANTINE_REVIEW", 0),
            "accounts": account_list,
        }
    finally:
        conn.close()


if __name__ == "__main__":
    mcp.run()
