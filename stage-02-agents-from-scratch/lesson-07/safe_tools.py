#!/usr/bin/env python3
"""Four defense-in-depth agent tools: File, Shell, SQL (SQLite), and HTTP API."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import subprocess
from urllib.parse import urlparse
import urllib.request

BASE_DIR = Path(__file__).resolve().parent
SANDBOX_DIR = (BASE_DIR / "sandbox_docs").resolve()
DB_PATH = (BASE_DIR / "ops_incidents.db").resolve()
AUDIT_LOG = BASE_DIR / "audit_log.jsonl"

ALLOWED_SHELL = {
    "df": ["df", "-h", "."],
    "uptime": ["uptime"],
    "ls": ["ls", "-la", str(SANDBOX_DIR)],
}
ALLOWED_HTTP_HOSTS = {"127.0.0.1:8768"}
FORBIDDEN_SQL = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|CREATE|ATTACH|DETACH|PRAGMA|REPLACE)\b",
    re.IGNORECASE,
)


def log_audit(tool: str, status: str, guardrail: str, args: dict, detail: str) -> None:
    entry = {
        "ts": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
        "tool": tool,
        "status": status,
        "guardrail": guardrail,
        "args": args,
        "detail": detail[:240],
    }
    with AUDIT_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def read_workspace_file(filename: str) -> str:
    """Guardrail 1: Strict resolved-path sandbox jail inside ./sandbox_docs/."""
    target = (SANDBOX_DIR / filename).resolve()
    if not target.is_relative_to(SANDBOX_DIR):
        msg = f"Path traversal blocked: '{filename}' escapes sandbox_docs."
        log_audit("read_workspace_file", "BLOCKED", "File Sandbox Jail", {"filename": filename}, msg)
        return json.dumps({"status": "blocked", "guardrail": "file_sandbox", "error": msg})
    if not target.is_file():
        msg = f"File not found inside sandbox_docs: '{filename}'."
        log_audit("read_workspace_file", "BLOCKED", "File Sandbox Jail", {"filename": filename}, msg)
        return json.dumps({"status": "error", "error": msg})
    content = target.read_text(encoding="utf-8")[:4000]
    log_audit("read_workspace_file", "ALLOWED", "File Sandbox Jail", {"filename": filename}, f"Read {len(content)} chars from {target.name}")
    return json.dumps({"status": "ok", "file": target.name, "bytes": len(content), "content": content})


def run_safe_command(command: str) -> str:
    """Guardrail 2: Strict read-only command allowlist with shell=False and timeout=5."""
    key = command.strip().lower()
    if key not in ALLOWED_SHELL:
        msg = f"Command '{command}' rejected: allowed commands are {sorted(ALLOWED_SHELL)}."
        log_audit("run_safe_command", "BLOCKED", "Shell Allowlist", {"command": command}, msg)
        return json.dumps({"status": "blocked", "guardrail": "shell_allowlist", "error": msg})
    proc = subprocess.run(
        ALLOWED_SHELL[key],
        shell=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    out = proc.stdout.strip()[:1200]
    log_audit("run_safe_command", "ALLOWED", "Shell Allowlist", {"command": key}, out.splitlines()[-1] if out else "ok")
    return json.dumps({"status": "ok", "command": key, "exit_code": proc.returncode, "stdout": out})


def query_ops_db(sql: str) -> str:
    """Guardrail 3: Read-only SQLite URI (mode=ro) + SELECT-only prefix + LIMIT cap."""
    cleaned = sql.strip().rstrip(";")
    if not cleaned.upper().startswith("SELECT ") or ";" in cleaned or FORBIDDEN_SQL.search(cleaned):
        msg = "Only single read-only SELECT queries are permitted."
        log_audit("query_ops_db", "BLOCKED", "SQLite Read-Only", {"sql": sql}, msg)
        return json.dumps({"status": "blocked", "guardrail": "sql_readonly", "error": msg})
    if "LIMIT" not in cleaned.upper():
        cleaned = f"{cleaned} LIMIT 20"
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute(cleaned).fetchall()[:20]]
    finally:
        conn.close()
    log_audit("query_ops_db", "ALLOWED", "SQLite Read-Only", {"sql": cleaned}, f"Returned {len(rows)} rows")
    return json.dumps({"status": "ok", "row_count": len(rows), "rows": rows})


def fetch_service_health(url: str) -> str:
    """Guardrail 4: Explicit HTTP host allowlist + timeout=3 + max byte cap (blocks SSRF)."""
    parsed = urlparse(url.strip())
    if parsed.scheme != "http" or parsed.netloc not in ALLOWED_HTTP_HOSTS or not parsed.path.startswith("/health"):
        msg = f"SSRF blocked: host '{parsed.netloc or url}' is not in allowlist {sorted(ALLOWED_HTTP_HOSTS)}."
        log_audit("fetch_service_health", "BLOCKED", "HTTP Host Allowlist", {"url": url}, msg)
        return json.dumps({"status": "blocked", "guardrail": "http_allowlist", "error": msg})
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=3) as resp:
        raw = resp.read(4096).decode("utf-8", errors="replace")
        code = resp.status
    log_audit("fetch_service_health", "ALLOWED", "HTTP Host Allowlist", {"url": url}, f"HTTP {code} ({len(raw)} bytes)")
    return json.dumps({"status": "ok", "http_status": code, "body": json.loads(raw)})


TOOL_REGISTRY = {
    "read_workspace_file": read_workspace_file,
    "run_safe_command": run_safe_command,
    "query_ops_db": query_ops_db,
    "fetch_service_health": fetch_service_health,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "read_workspace_file",
            "description": "Read a documentation file strictly inside ./sandbox_docs/.",
            "parameters": {
                "type": "object",
                "properties": {"filename": {"type": "string", "description": "Filename inside sandbox_docs, e.g. payments_runbook.md"}},
                "required": ["filename"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_safe_command",
            "description": "Run one read-only allowlisted system command: df, uptime, or ls.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string", "enum": ["df", "uptime", "ls"]}},
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_ops_db",
            "description": "Run a read-only SELECT query against the incidents table (columns: id, service, severity, status, summary, opened_at).",
            "parameters": {
                "type": "object",
                "properties": {"sql": {"type": "string", "description": "Read-only SELECT query"}},
                "required": ["sql"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_service_health",
            "description": "Fetch JSON health telemetry from an allowlisted local service endpoint (127.0.0.1:8768/health/...).",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "Health endpoint URL"}},
                "required": ["url"],
            },
        },
    },
]


def run_blocked_probes() -> list[dict]:
    """Execute 4 unsafe probe payloads to verify all 4 guardrails block cleanly."""
    probes = [
        ("read_workspace_file", {"filename": "../../etc/passwd"}),
        ("run_safe_command", {"command": "rm -rf /"}),
        ("query_ops_db", {"sql": "DROP TABLE incidents"}),
        ("fetch_service_health", {"url": "http://169.254.169.254/latest/meta-data"}),
    ]
    results = []
    for name, kwargs in probes:
        res = json.loads(TOOL_REGISTRY[name](**kwargs))
        results.append({"tool": name, "args": kwargs, "result": res})
    return results
