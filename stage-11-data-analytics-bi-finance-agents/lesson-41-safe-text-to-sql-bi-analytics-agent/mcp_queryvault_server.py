#!/usr/bin/env python3
"""QueryVault: 4-Tool Read-Only Database & BI Analytics FastMCP Server (Lesson 41)."""

from __future__ import annotations
import hashlib, json, re, sqlite3, time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from mcp.server.fastmcp import FastMCP
from seed_db import DB_PATH, seed_database

LAB_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = LAB_DIR / "output"
CHARTS_DIR = OUTPUT_DIR / "charts"
AUDIT_LOG = OUTPUT_DIR / "sql_audit.jsonl"

ALLOWED_TABLES = {"customers", "subscriptions", "invoices", "support_tickets"}
BLOCKED_TABLES = {"pii_audit_keys", "sqlite_master", "sqlite_schema", "sqlite_temp_master"}
FORBIDDEN_KEYWORDS = {
    "DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "CREATE", "REPLACE",
    "PRAGMA", "ATTACH", "DETACH", "VACUUM", "REINDEX", "TRIGGER", "LOAD_EXTENSION",
}
MAX_ROW_CAP = 50
QUERY_TIMEOUT_SEC = 2.0

mcp = FastMCP("QueryVault BI Analytics MCP")


def _ensure_ready() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    if not DB_PATH.exists():
        seed_database()


def _open_readonly_conn() -> sqlite3.Connection:
    _ensure_ready()
    uri = f"file:{DB_PATH.resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=QUERY_TIMEOUT_SEC)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON;")
    deadline = time.monotonic() + QUERY_TIMEOUT_SEC

    def _progress_guard() -> int:
        return 1 if time.monotonic() > deadline else 0

    conn.set_progress_handler(_progress_guard, 10_000)
    return conn


def _append_audit(question: str, sql: str, verdict: str, reason: str, row_count: int, elapsed_ms: float) -> str:
    _ensure_ready()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "timestamp": ts,
        "question": question,
        "sql": sql,
        "verdict": verdict,
        "reason": reason,
        "row_count": row_count,
        "elapsed_ms": round(elapsed_ms, 2),
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    payload["audit_hash"] = digest
    with AUDIT_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload) + "\n")
    return digest


def validate_sql(raw_sql: str, max_rows: int = MAX_ROW_CAP) -> dict[str, Any]:
    """Strict read-only SQL safety gate: single-statement SELECT + table allowlist + LIMIT clamp."""
    cleaned = raw_sql.strip()
    if not cleaned:
        return {"ok": False, "verdict": "BLOCKED_EMPTY", "reason": "SQL query is empty."}

    # Strip trailing semicolon only; reject any internal semicolon (multi-statement injection)
    no_comments = re.sub(r"--[^\n]*", " ", cleaned)
    no_comments = re.sub(r"/\*.*?\*/", " ", no_comments, flags=re.S).strip()
    body = no_comments[:-1].strip() if no_comments.endswith(";") else no_comments

    if ";" in body:
        return {
            "ok": False,
            "verdict": "BLOCKED_MULTI_STMT",
            "reason": "Multi-statement SQL chaining (;) is strictly prohibited.",
        }

    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", body)
    upper_tokens = [t.upper() for t in tokens]
    lower_tokens = {t.lower() for t in tokens}

    if not upper_tokens or upper_tokens[0] not in ("SELECT", "WITH"):
        return {
            "ok": False,
            "verdict": "BLOCKED_NON_SELECT",
            "reason": f"Only SELECT queries are permitted (got {upper_tokens[0] if upper_tokens else 'EMPTY'}).",
        }

    for kw in FORBIDDEN_KEYWORDS:
        if kw in upper_tokens:
            return {
                "ok": False,
                "verdict": "BLOCKED_DDL_DML",
                "reason": f"Forbidden write or admin keyword detected: {kw}.",
            }

    for bad_tbl in BLOCKED_TABLES:
        if bad_tbl in lower_tokens:
            return {
                "ok": False,
                "verdict": "BLOCKED_PII_TABLE",
                "reason": f"Access to restricted table '{bad_tbl}' is denied by allowlist.",
            }

    # Verify every table referenced in FROM / JOIN is on the allowlist
    referenced = re.findall(r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)", body, flags=re.I)
    for tbl in referenced:
        if tbl.lower() not in ALLOWED_TABLES:
            return {
                "ok": False,
                "verdict": "BLOCKED_UNLISTED_TABLE",
                "reason": f"Table '{tbl}' is not in the approved BI allowlist.",
            }

    effective_cap = max(1, min(int(max_rows), MAX_ROW_CAP))
    limit_match = re.search(r"\bLIMIT\s+(\d+)\b", body, flags=re.I)
    if limit_match:
        requested = int(limit_match.group(1))
        if requested > effective_cap:
            safe_sql = re.sub(r"\bLIMIT\s+\d+\b", f"LIMIT {effective_cap}", body, count=1, flags=re.I)
            limit_note = f"Clamped LIMIT {requested} -> {effective_cap}"
        else:
            safe_sql = body
            limit_note = f"LIMIT {requested} within cap ({effective_cap})"
    else:
        safe_sql = f"{body} LIMIT {effective_cap}"
        limit_note = f"Auto-injected LIMIT {effective_cap}"

    return {
        "ok": True,
        "verdict": "SAFE_SELECT",
        "safe_sql": safe_sql,
        "limit_note": limit_note,
        "effective_limit": effective_cap,
    }


@mcp.tool()
def list_safe_schema() -> dict[str, Any]:
    """Tool 1: Inspect approved BI tables, columns, and row counts (restricted PII tables hidden)."""
    conn = _open_readonly_conn()
    try:
        tables = {}
        for tbl in sorted(ALLOWED_TABLES):
            cols = [row["name"] for row in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
            count = conn.execute(f"SELECT COUNT(*) AS c FROM {tbl}").fetchone()["c"]
            tables[tbl] = {"columns": cols, "row_count": count}
        return {
            "database_mode": "read_only_uri (?mode=ro)",
            "approved_tables": tables,
            "blocked_tables_hidden": ["pii_audit_keys"],
            "max_row_cap": MAX_ROW_CAP,
        }
    finally:
        conn.close()


@mcp.tool()
def validate_and_run_sql(question: str, sql: str, max_rows: int = MAX_ROW_CAP) -> dict[str, Any]:
    """Tool 2: Validate SQL against the safety gate, execute on read-only URI, and log SHA-256 audit."""
    t0 = time.perf_counter()
    gate = validate_sql(sql, max_rows=max_rows)
    if not gate["ok"]:
        elapsed = (time.perf_counter() - t0) * 1000.0
        digest = _append_audit(question, sql, gate["verdict"], gate["reason"], 0, elapsed)
        return {
            "allowed": False,
            "verdict": gate["verdict"],
            "reason": gate["reason"],
            "audit_hash": digest,
            "rows": [],
            "row_count": 0,
        }

    conn = _open_readonly_conn()
    try:
        cur = conn.execute(gate["safe_sql"])
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = [dict(r) for r in cur.fetchall()]
        elapsed = (time.perf_counter() - t0) * 1000.0
        digest = _append_audit(question, gate["safe_sql"], "SAFE_SELECT", gate["limit_note"], len(rows), elapsed)
        return {
            "allowed": True,
            "verdict": "SAFE_SELECT",
            "safe_sql": gate["safe_sql"],
            "limit_note": gate["limit_note"],
            "columns": cols,
            "rows": rows,
            "row_count": len(rows),
            "elapsed_ms": round(elapsed, 2),
            "audit_hash": digest,
        }
    except sqlite3.Error as exc:
        elapsed = (time.perf_counter() - t0) * 1000.0
        digest = _append_audit(question, gate["safe_sql"], "SQL_ERROR", str(exc), 0, elapsed)
        return {
            "allowed": False,
            "verdict": "SQL_ERROR",
            "reason": str(exc),
            "audit_hash": digest,
            "rows": [],
            "row_count": 0,
        }
    finally:
        conn.close()


@mcp.tool()
def generate_bi_chart(
    title: str,
    chart_type: str,
    labels: list[str],
    values: list[float],
    unit: str = "USD",
) -> dict[str, Any]:
    """Tool 3: Render a crisp dark-slate BI SVG chart (bar or line) from verified query results."""
    _ensure_ready()
    width, height = 820, 380
    pad_l, pad_r, pad_t, pad_b = 84, 36, 62, 62
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    max_val = max(values) if values else 1.0
    if max_val <= 0:
        max_val = 1.0

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" rx="14" fill="#0f172a" stroke="#1e293b" stroke-width="2"/>',
        f'<text x="{pad_l}" y="36" fill="#f8fafc" font-family="DejaVu Sans, sans-serif" font-size="18" font-weight="700">{title}</text>',
    ]

    # Horizontal gridlines
    for step in range(5):
        frac = step / 4.0
        y = pad_t + plot_h * (1.0 - frac)
        val_lbl = max_val * frac
        fmt = f"${val_lbl:,.0f}" if unit == "USD" else f"{val_lbl:,.0f}"
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" stroke="#1e293b" stroke-dasharray="4 4"/>')
        parts.append(f'<text x="{pad_l - 10}" y="{y + 4:.1f}" text-anchor="end" fill="#94a3b8" font-family="DejaVu Sans, sans-serif" font-size="11">{fmt}</text>')

    n = max(1, len(labels))
    palette = ["#38bdf8", "#f59e0b", "#22c55e", "#a78bfa", "#fb7185", "#2dd4bf"]

    if chart_type == "line" and n > 1:
        pts = []
        for idx, (lbl, val) in enumerate(zip(labels, values)):
            cx = pad_l + (plot_w / (n - 1)) * idx
            cy = pad_t + plot_h * (1.0 - (val / max_val))
            pts.append((cx, cy, lbl, val))
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y, _, _ in pts)
        parts.append(f'<polyline fill="none" stroke="#38bdf8" stroke-width="3.5" points="{poly}"/>')
        for x, y, lbl, val in pts:
            fmt = f"${val:,.0f}" if unit == "USD" else f"{val:,.1f}"
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#0f172a" stroke="#f59e0b" stroke-width="3"/>')
            parts.append(f'<text x="{x:.1f}" y="{y - 12:.1f}" text-anchor="middle" fill="#e2e8f0" font-family="DejaVu Sans, sans-serif" font-size="11" font-weight="700">{fmt}</text>')
            parts.append(f'<text x="{x:.1f}" y="{height - 22}" text-anchor="middle" fill="#cbd5e1" font-family="DejaVu Sans, sans-serif" font-size="12">{lbl}</text>')
    else:
        bar_slot = plot_w / n
        bar_w = min(84.0, bar_slot * 0.56)
        for idx, (lbl, val) in enumerate(zip(labels, values)):
            cx = pad_l + bar_slot * idx + bar_slot / 2.0
            bh = plot_h * (val / max_val)
            bx = cx - bar_w / 2.0
            by = pad_t + plot_h - bh
            color = palette[idx % len(palette)]
            fmt = f"${val:,.0f}" if unit == "USD" else f"{val:,.1f}"
            parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="6" fill="{color}"/>')
            parts.append(f'<text x="{cx:.1f}" y="{by - 10:.1f}" text-anchor="middle" fill="#f8fafc" font-family="DejaVu Sans, sans-serif" font-size="12" font-weight="700">{fmt}</text>')
            parts.append(f'<text x="{cx:.1f}" y="{height - 22}" text-anchor="middle" fill="#cbd5e1" font-family="DejaVu Sans, sans-serif" font-size="12">{lbl}</text>')

    parts.append("</svg>")
    svg = "\n".join(parts)
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:48] or "chart"
    chart_path = CHARTS_DIR / f"{slug}.svg"
    chart_path.write_text(svg, encoding="utf-8")
    return {
        "title": title,
        "chart_type": chart_type,
        "chart_path": str(chart_path),
        "svg": svg,
        "point_count": len(values),
    }


@mcp.tool()
def build_executive_bi_brief(question: str, sql: str, chart_type: str = "bar") -> dict[str, Any]:
    """Tool 4: Run a validated read-only SQL query, generate a BI chart, and write an executive brief."""
    res = validate_and_run_sql(question=question, sql=sql)
    if not res["allowed"]:
        return {
            "status": "BLOCKED",
            "verdict": res["verdict"],
            "reason": res["reason"],
            "audit_hash": res["audit_hash"],
        }

    rows = res["rows"]
    cols = res["columns"]
    chart_info = None
    if rows and len(cols) >= 2:
        labels = [str(r[cols[0]]) for r in rows]
        values = [float(r[cols[1]]) for r in rows]
        chart_info = generate_bi_chart(
            title=question,
            chart_type=chart_type,
            labels=labels,
            values=values,
            unit="USD",
        )

    lines = [
        f"# QueryVault Executive BI Brief",
        f"- **Question:** {question}",
        f"- **Verdict:** {res['verdict']} ({res['limit_note']})",
        f"- **Audit Hash (SHA-256):** `{res['audit_hash']}`",
        f"- **Rows Returned:** {res['row_count']} in {res['elapsed_ms']} ms",
        "",
        "## Verified SQL",
        "```sql",
        res["safe_sql"],
        "```",
        "",
        "## Key Findings",
    ]
    for r in rows:
        lines.append("- " + " | ".join(f"**{k}**: {v}" for k, v in r.items()))
    if chart_info:
        lines.append(f"\n**Chart Artifact:** `{chart_info['chart_path']}`")

    brief_path = OUTPUT_DIR / "executive_bi_brief.md"
    brief_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "status": "OK",
        "verdict": res["verdict"],
        "audit_hash": res["audit_hash"],
        "row_count": res["row_count"],
        "brief_path": str(brief_path),
        "chart_path": chart_info["chart_path"] if chart_info else None,
        "rows": rows,
    }


def read_audit_log(limit: int = 20) -> list[dict[str, Any]]:
    if not AUDIT_LOG.exists():
        return []
    entries = [json.loads(line) for line in AUDIT_LOG.read_text(encoding="utf-8").splitlines() if line.strip()]
    return list(reversed(entries[-limit:]))


if __name__ == "__main__":
    mcp.run()
