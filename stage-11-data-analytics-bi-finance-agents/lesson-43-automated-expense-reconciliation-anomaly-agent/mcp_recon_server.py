#!/usr/bin/env python3
"""ReconGuard: 4-Tool FastMCP Server for Automated Expense Reconciliation & Tamper-Evident Audit Trail."""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import sqlite3
import statistics
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

DATA_DIR = Path(__file__).parent / "data"
CSV_PATH = DATA_DIR / "card_transactions.csv"
RECEIPTS_PATH = DATA_DIR / "submitted_receipts.json"
DB_PATH = DATA_DIR / "reconguard.db"

POLICY_AUTO_CEILING = Decimal("500.00")
BANNED_CATEGORIES = {"retail", "gambling", "luxury"}
GENESIS_HASH = "0" * 64

mcp = FastMCP("ReconGuard")


def q2(value: Decimal | str) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def sha256_hex(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def init_db(db_path: Path = DB_PATH, reset: bool = False) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    if reset:
        conn.executescript("DROP TABLE IF EXISTS reconciliations; DROP TABLE IF EXISTS audit_trail;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS reconciliations (
            txn_id TEXT PRIMARY KEY,
            employee_id TEXT NOT NULL,
            employee_name TEXT NOT NULL,
            vendor TEXT NOT NULL,
            txn_date TEXT NOT NULL,
            txn_time TEXT NOT NULL,
            category TEXT NOT NULL,
            amount TEXT NOT NULL,
            receipt_id TEXT,
            matched INTEGER NOT NULL,
            status TEXT NOT NULL,
            anomalies_json TEXT NOT NULL,
            fingerprint TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit_trail (
            seq INTEGER PRIMARY KEY AUTOINCREMENT,
            txn_id TEXT NOT NULL,
            decision TEXT NOT NULL,
            amount TEXT NOT NULL,
            anomalies_json TEXT NOT NULL,
            prev_hash TEXT NOT NULL,
            entry_hash TEXT NOT NULL
        );
        """
    )
    conn.commit()
    return conn


@mcp.tool()
def ingest_and_match_expenses(
    csv_path: str = str(CSV_PATH),
    receipts_path: str = str(RECEIPTS_PATH),
) -> dict[str, Any]:
    """Tool 1: Load corporate card charges and receipts, perform exact Decimal matching, and compute SHA-256 fingerprints."""
    with Path(csv_path).open(encoding="utf-8") as f:
        txns = list(csv.DictReader(f))
    receipts = json.loads(Path(receipts_path).read_text(encoding="utf-8"))
    receipt_by_txn = {r["txn_id"]: r for r in receipts}

    items: list[dict[str, Any]] = []
    batch_total = Decimal("0.00")
    matched_count = 0

    for row in txns:
        amt = q2(row["amount"])
        batch_total += amt
        rcp = receipt_by_txn.get(row["txn_id"])
        matched = False
        receipt_id = None
        image_ref = None
        if rcp is not None:
            rcp_amt = q2(rcp["amount"])
            if (
                rcp_amt == amt
                and rcp["vendor"].strip().lower() == row["vendor"].strip().lower()
                and rcp["receipt_date"] == row["txn_date"]
            ):
                matched = True
                matched_count += 1
            receipt_id = rcp["receipt_id"]
            image_ref = rcp["image_ref"]

        fp_basis = f"{row['employee_id']}|{row['vendor'].lower()}|{row['txn_date']}|{amt}"
        items.append(
            {
                "txn_id": row["txn_id"],
                "employee_id": row["employee_id"],
                "employee_name": row["employee_name"],
                "vendor": row["vendor"],
                "txn_date": row["txn_date"],
                "txn_time": row["txn_time"],
                "category": row["category"],
                "amount": str(amt),
                "receipt_id": receipt_id,
                "image_ref": image_ref,
                "matched": matched,
                "fingerprint": sha256_hex(fp_basis),
            }
        )

    return {
        "total_transactions": len(items),
        "matched_count": matched_count,
        "unmatched_count": len(items) - matched_count,
        "batch_total_usd": str(q2(batch_total)),
        "items": items,
    }


@mcp.tool()
def detect_expense_anomalies(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Tool 2: Flag duplicates, split-transaction structuring, policy/weekend violations, and statistical outliers."""
    amounts_float = [float(Decimal(it["amount"])) for it in items]
    sorted_vals = sorted(amounts_float)
    n = len(sorted_vals)
    q1 = sorted_vals[n // 4]
    q3 = sorted_vals[(3 * n) // 4]
    iqr = q3 - q1
    iqr_upper_fence = q3 + 1.5 * iqr
    mean_val = statistics.mean(amounts_float)
    stdev_val = statistics.pstdev(amounts_float) or 1.0

    same_day_groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        key = (it["employee_id"], it["vendor"].lower(), it["txn_date"])
        same_day_groups[key].append(it)

    structuring_ids: set[str] = set()
    for _key, grp in same_day_groups.items():
        sub_limit = [g for g in grp if Decimal(g["amount"]) < POLICY_AUTO_CEILING]
        if len(sub_limit) >= 2:
            combined = sum((Decimal(g["amount"]) for g in sub_limit), Decimal("0.00"))
            distinct_refs = {g.get("image_ref") or g["txn_id"] for g in sub_limit}
            if combined >= POLICY_AUTO_CEILING and len(distinct_refs) >= 2:
                for g in sub_limit:
                    structuring_ids.add(g["txn_id"])

    seen_fingerprints: dict[str, str] = {}
    seen_images: dict[str, str] = {}
    evaluated: list[dict[str, Any]] = []
    flagged_count = 0

    for it in items:
        flags: list[str] = []
        amt = Decimal(it["amount"])
        amt_f = float(amt)
        z_score = round((amt_f - mean_val) / stdev_val, 2)

        if not it["matched"]:
            flags.append("MISSING_RECEIPT")

        fp = it["fingerprint"]
        img = it.get("image_ref")
        if fp in seen_fingerprints or (img and img in seen_images):
            orig = seen_fingerprints.get(fp) or seen_images.get(img or "")
            flags.append(f"DUPLICATE_REIMBURSEMENT(of={orig})")
        else:
            seen_fingerprints[fp] = it["txn_id"]
            if img:
                seen_images[img] = it["txn_id"]

        if it["txn_id"] in structuring_ids:
            flags.append("SPLIT_STRUCTURING(<500_THRESHOLD)")

        day_of_week = dt.date.fromisoformat(it["txn_date"]).weekday()
        if day_of_week >= 5:
            flags.append("WEEKEND_POLICY_VIOLATION")
        if it["category"].lower() in BANNED_CATEGORIES:
            flags.append(f"BANNED_CATEGORY({it['category']})")
        if amt > POLICY_AUTO_CEILING:
            flags.append(f"EXCEEDS_POLICY_CEILING(${POLICY_AUTO_CEILING})")

        if amt_f > iqr_upper_fence or z_score >= 2.0:
            flags.append(f"STATISTICAL_OUTLIER(z={z_score},iqr_fence=${iqr_upper_fence:.2f})")

        if flags:
            flagged_count += 1

        evaluated.append({**it, "z_score": z_score, "anomalies": flags})

    return {
        "total_evaluated": len(evaluated),
        "clean_count": len(evaluated) - flagged_count,
        "flagged_count": flagged_count,
        "iqr_upper_fence_usd": f"{iqr_upper_fence:.2f}",
        "batch_mean_usd": f"{mean_val:.2f}",
        "items": evaluated,
    }


@mcp.tool()
def route_reconciliation_decisions(
    evaluated_items: list[dict[str, Any]],
    reset: bool = False,
    db_path: str = str(DB_PATH),
) -> dict[str, Any]:
    """Tool 3: Auto-approve clean items, quarantine anomalies, and append SHA-256 hash-chained audit entries."""
    conn = init_db(Path(db_path), reset=reset)
    cur = conn.cursor()

    row = cur.execute("SELECT seq, entry_hash FROM audit_trail ORDER BY seq DESC LIMIT 1").fetchone()
    prev_hash = row["entry_hash"] if row else GENESIS_HASH
    next_seq = (row["seq"] + 1) if row else 1

    approved_count = 0
    quarantined_count = 0
    approved_total = Decimal("0.00")
    quarantined_total = Decimal("0.00")

    for it in evaluated_items:
        amt = q2(it["amount"])
        anomalies = it.get("anomalies", [])
        decision = "AUTO_APPROVED" if not anomalies else "QUARANTINED"
        flags_json = json.dumps(anomalies)

        if decision == "AUTO_APPROVED":
            approved_count += 1
            approved_total += amt
        else:
            quarantined_count += 1
            quarantined_total += amt

        cur.execute(
            """
            INSERT OR REPLACE INTO reconciliations
            (txn_id, employee_id, employee_name, vendor, txn_date, txn_time, category,
             amount, receipt_id, matched, status, anomalies_json, fingerprint)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                it["txn_id"], it["employee_id"], it["employee_name"], it["vendor"],
                it["txn_date"], it["txn_time"], it["category"], str(amt),
                it.get("receipt_id"), int(bool(it["matched"])), decision,
                flags_json, it["fingerprint"],
            ),
        )

        chain_payload = f"{next_seq}|{it['txn_id']}|{decision}|{amt}|{flags_json}|{prev_hash}"
        entry_hash = sha256_hex(chain_payload)
        cur.execute(
            """
            INSERT INTO audit_trail (seq, txn_id, decision, amount, anomalies_json, prev_hash, entry_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (next_seq, it["txn_id"], decision, str(amt), flags_json, prev_hash, entry_hash),
        )
        prev_hash = entry_hash
        next_seq += 1

    conn.commit()
    conn.close()

    return {
        "approved_count": approved_count,
        "approved_total_usd": str(q2(approved_total)),
        "quarantined_count": quarantined_count,
        "quarantined_total_usd": str(q2(quarantined_total)),
        "chain_tip_hash": prev_hash,
    }


@mcp.tool()
def generate_audit_reconciliation_report(db_path: str = str(DB_PATH)) -> dict[str, Any]:
    """Tool 4: Produce deterministic reconciliation summary and cryptographically verify the SHA-256 audit hash chain."""
    conn = init_db(Path(db_path), reset=False)
    recs = conn.execute("SELECT * FROM reconciliations ORDER BY txn_id").fetchall()
    audit_rows = conn.execute("SELECT * FROM audit_trail ORDER BY seq").fetchall()
    conn.close()

    approved_total = Decimal("0.00")
    quarantined_total = Decimal("0.00")
    matched_count = 0
    approved_count = 0
    quarantined_count = 0

    for r in recs:
        amt = q2(r["amount"])
        if r["matched"]:
            matched_count += 1
        if r["status"] == "AUTO_APPROVED":
            approved_count += 1
            approved_total += amt
        else:
            quarantined_count += 1
            quarantined_total += amt

    expected_prev = GENESIS_HASH
    chain_valid = True
    broken_seq = None
    tip_hash = GENESIS_HASH

    for a in audit_rows:
        payload = f"{a['seq']}|{a['txn_id']}|{a['decision']}|{a['amount']}|{a['anomalies_json']}|{expected_prev}"
        recomputed = sha256_hex(payload)
        if a["prev_hash"] != expected_prev or a["entry_hash"] != recomputed:
            chain_valid = False
            broken_seq = a["seq"]
            break
        expected_prev = a["entry_hash"]
        tip_hash = a["entry_hash"]

    return {
        "total_transactions": len(recs),
        "matched_count": matched_count,
        "approved_count": approved_count,
        "approved_total_usd": str(q2(approved_total)),
        "quarantined_count": quarantined_count,
        "quarantined_total_usd": str(q2(quarantined_total)),
        "batch_total_usd": str(q2(approved_total + quarantined_total)),
        "audit_entries": len(audit_rows),
        "chain_valid": chain_valid,
        "broken_seq": broken_seq,
        "chain_tip_hash": tip_hash,
    }


if __name__ == "__main__":
    mcp.run()
