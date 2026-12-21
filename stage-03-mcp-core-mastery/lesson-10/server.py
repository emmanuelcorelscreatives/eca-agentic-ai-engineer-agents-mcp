"""Lesson 10: Ops & DevOps FastMCP Server exposing three typed MCP tools."""

from pathlib import Path
import shutil
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ops-mcp-server")
LAB_DIR = Path(__file__).resolve().parent


@mcp.tool()
def check_disk_usage(path: str = "/workspace") -> dict:
    """Inspect real disk capacity and health status for a mounted directory."""
    target = Path(path).resolve()
    if not target.exists():
        raise ValueError(f"Path does not exist: {path}")
    usage = shutil.disk_usage(target)
    total_gb = round(usage.total / (1024 ** 3), 2)
    used_gb = round(usage.used / (1024 ** 3), 2)
    free_gb = round(usage.free / (1024 ** 3), 2)
    used_pct = round((usage.used / usage.total) * 100, 1)
    status = "critical" if used_pct >= 90 else "warning" if used_pct >= 75 else "healthy"
    return {
        "path": str(target),
        "total_gb": total_gb,
        "used_gb": used_gb,
        "free_gb": free_gb,
        "used_percent": used_pct,
        "status": status,
    }


@mcp.tool()
def inspect_log_errors(log_file: str = "sample_app.log", severity: str = "ERROR") -> dict:
    """Scan a lab log file and return structured entries matching a severity level."""
    allowed = {"INFO", "WARN", "ERROR"}
    level = severity.upper().strip()
    if level not in allowed:
        raise ValueError(f"Severity must be one of {sorted(allowed)}, got '{severity}'")
    target = (LAB_DIR / log_file).resolve()
    if target.parent != LAB_DIR or not target.is_file():
        raise ValueError(f"Log file not found in lab directory: {log_file}")
    lines = target.read_text(encoding="utf-8").splitlines()
    matches = []
    for line_no, text in enumerate(lines, start=1):
        if f" {level} " in text:
            matches.append({"line": line_no, "entry": text})
    return {
        "log_file": target.name,
        "severity": level,
        "total_lines": len(lines),
        "match_count": len(matches),
        "matches": matches,
    }


@mcp.tool()
def calculate_sla_uptime(downtime_minutes: float, period_days: int = 30) -> dict:
    """Calculate service uptime percentage and check against a 99.9% SLA target."""
    if downtime_minutes < 0:
        raise ValueError("downtime_minutes must be zero or positive")
    if period_days <= 0:
        raise ValueError("period_days must be greater than zero")
    total_minutes = period_days * 24 * 60
    if downtime_minutes > total_minutes:
        raise ValueError("downtime_minutes cannot exceed total period minutes")
    uptime_pct = round(((total_minutes - downtime_minutes) / total_minutes) * 100, 4)
    allowed_99_9 = round(total_minutes * 0.001, 2)
    meets_99_9 = uptime_pct >= 99.9
    if uptime_pct >= 99.99:
        tier = "Four Nines (99.99%+)"
    elif meets_99_9:
        tier = "Three Nines (99.9%+)"
    else:
        tier = "Below 99.9% SLA"
    return {
        "period_days": period_days,
        "total_minutes": total_minutes,
        "downtime_minutes": downtime_minutes,
        "uptime_percent": uptime_pct,
        "allowed_downtime_99_9_min": allowed_99_9,
        "meets_99_9_sla": meets_99_9,
        "sla_tier": tier,
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
