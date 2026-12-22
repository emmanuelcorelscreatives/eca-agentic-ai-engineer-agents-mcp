#!/usr/bin/env python3
"""SentinelPR 4-Tool MCP PR & Security Static-Analysis Server (stdio transport).
Tools: parse_pr_diff, run_security_scan, evaluate_merge_gate, generate_review_report."""

import ast
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("sentinelpr-security-server")
BASE_DIR = Path(__file__).resolve().parent

SECRET_RE = re.compile(
    r"""(?P<var>[A-Z0-9_]*(?:SECRET|API_KEY|TOKEN|PASSWORD)[A-Z0-9_]*)\s*=\s*["\'](?P<val>[A-Za-z0-9_\-]{16,})["\']"""
)
SQL_KEYWORDS_RE = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE)\b", re.IGNORECASE)
SEVERITY_PENALTY = {"CRITICAL": 35, "HIGH": 20, "MEDIUM": 10, "LOW": 5}


def _resolve_path(raw_path: str) -> Path:
    p = Path(raw_path)
    return p if p.is_absolute() else (BASE_DIR / p).resolve()


def _parse_unified_diff(diff_text: str) -> dict:
    files = []
    cur_file = None
    cur_line = 0
    total_added = 0
    total_removed = 0

    for raw in diff_text.splitlines():
        if raw.startswith("+++ b/"):
            fname = raw[6:].strip()
            cur_file = {"file": fname, "added_lines": [], "removed_count": 0}
            files.append(cur_file)
        elif raw.startswith("@@ "):
            m = re.search(r"\+(\d+)", raw)
            cur_line = int(m.group(1)) if m else 1
        elif cur_file is not None and raw.startswith("+") and not raw.startswith("+++"):
            cur_file["added_lines"].append({"line": cur_line, "code": raw[1:]})
            cur_line += 1
            total_added += 1
        elif cur_file is not None and raw.startswith("-") and not raw.startswith("---"):
            cur_file["removed_count"] += 1
            total_removed += 1
        elif cur_file is not None and raw.startswith(" "):
            cur_line += 1

    return {
        "files_changed": len(files),
        "total_added": total_added,
        "total_removed": total_removed,
        "files": files,
    }


def _scan_file_entries(fname: str, added_lines: list[dict]) -> list[dict]:
    findings = []
    line_map = {item["line"]: item["code"] for item in added_lines}

    # 1. Regex check for hardcoded secrets (CWE-798)
    for item in added_lines:
        m = SECRET_RE.search(item["code"])
        if m:
            findings.append({
                "id": f"SEC-798-{fname}-{item['line']}",
                "severity": "CRITICAL",
                "cwe": "CWE-798",
                "rule": "hardcoded-secret",
                "file": fname,
                "line": item["line"],
                "snippet": item["code"].strip(),
                "message": f"Hardcoded credential detected in {m.group('var')}.",
                "remediation": f"{m.group('var')} = os.environ.get(\"{m.group('var')}\", \"\")",
            })

    # 2. AST analysis over reconstructed Python source
    max_line = max(line_map.keys(), default=0)
    reconstructed = "\n".join(line_map.get(i, "") for i in range(1, max_line + 1))
    try:
        tree = ast.parse(reconstructed)
    except SyntaxError:
        tree = None

    if tree is not None:
        for node in ast.walk(tree):
            # SQL injection via f-string (CWE-89)
            if isinstance(node, ast.JoinedStr):
                const_text = " ".join(
                    v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str)
                )
                if SQL_KEYWORDS_RE.search(const_text):
                    ln = getattr(node, "lineno", 1)
                    findings.append({
                        "id": f"SEC-89-{fname}-{ln}",
                        "severity": "HIGH",
                        "cwe": "CWE-89",
                        "rule": "sql-injection-fstring",
                        "file": fname,
                        "line": ln,
                        "snippet": line_map.get(ln, "").strip(),
                        "message": "SQL query built via f-string interpolation risks SQL injection.",
                        "remediation": 'cursor.execute("SELECT * FROM invoices WHERE user_id = ?", (user_id,))',
                    })

            # Unsafe subprocess shell=True (CWE-78) & missing requests timeout (CWE-400)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                mod = getattr(node.func.value, "id", "")
                fn = node.func.attr
                kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                ln = getattr(node, "lineno", 1)

                if mod == "subprocess" and fn in ("run", "Popen", "call"):
                    sh = kw_map.get("shell")
                    if isinstance(sh, ast.Constant) and sh.value is True:
                        findings.append({
                            "id": f"SEC-78-{fname}-{ln}",
                            "severity": "HIGH",
                            "cwe": "CWE-78",
                            "rule": "subprocess-shell-true",
                            "file": fname,
                            "line": ln,
                            "snippet": line_map.get(ln, "").strip(),
                            "message": "subprocess call uses shell=True with dynamic input (OS command injection).",
                            "remediation": 'subprocess.run(["openssl", "dgst", "-sha256", token_path], shell=False, check=True)',
                        })

                if mod == "requests" and fn in ("get", "post", "put", "delete", "patch"):
                    if "timeout" not in kw_map:
                        findings.append({
                            "id": f"SEC-400-{fname}-{ln}",
                            "severity": "MEDIUM",
                            "cwe": "CWE-400",
                            "rule": "requests-missing-timeout",
                            "file": fname,
                            "line": ln,
                            "snippet": line_map.get(ln, "").strip(),
                            "message": f"Outbound requests.{fn}() call lacks an explicit timeout parameter.",
                            "remediation": "Add timeout=10 to prevent hung worker threads.",
                        })

    return findings


@mcp.tool()
def parse_pr_diff(diff_path: str) -> str:
    """Parse a unified pull-request diff into files, hunk line numbers, and added lines."""
    path = _resolve_path(diff_path)
    parsed = _parse_unified_diff(path.read_text(encoding="utf-8"))
    parsed["diff_path"] = str(diff_path)
    return json.dumps(parsed, indent=2)


@mcp.tool()
def run_security_scan(diff_path: str) -> str:
    """Run deterministic AST and regex static security analysis on a pull-request diff."""
    path = _resolve_path(diff_path)
    parsed = _parse_unified_diff(path.read_text(encoding="utf-8"))
    all_findings = []
    for fobj in parsed["files"]:
        all_findings.extend(_scan_file_entries(fobj["file"], fobj["added_lines"]))

    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for f in all_findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1

    result = {
        "diff_path": str(diff_path),
        "files_scanned": [f["file"] for f in parsed["files"]],
        "counts": {**counts, "total": len(all_findings)},
        "findings": all_findings,
    }
    return json.dumps(result, indent=2)


@mcp.tool()
def evaluate_merge_gate(findings_json: str, block_on: list[str] | None = None) -> str:
    """Evaluate policy-as-code merge gate against static-analysis findings."""
    policy_block = [s.upper() for s in (block_on or ["CRITICAL", "HIGH"])]
    scan = json.loads(findings_json)
    findings = scan.get("findings", [])

    blocking = [f for f in findings if f["severity"].upper() in policy_block]
    penalty = sum(SEVERITY_PENALTY.get(f["severity"].upper(), 0) for f in findings)
    score = max(0, 100 - penalty)

    if blocking:
        decision = "REQUEST_CHANGES"
        gate_status = "BLOCKED"
        reason = f"Blocked by {len(blocking)} finding(s) matching policy {policy_block}."
    else:
        decision = "APPROVE"
        gate_status = "PASSED"
        reason = "Zero blocking findings detected; PR satisfies security merge policy."

    return json.dumps({
        "decision": decision,
        "gate_status": gate_status,
        "audit_score": score,
        "block_on": policy_block,
        "blocking_count": len(blocking),
        "total_findings": len(findings),
        "policy_reason": reason,
    }, indent=2)


@mcp.tool()
def generate_review_report(
    pr_id: str,
    diff_path: str,
    findings_json: str,
    gate_json: str,
    output_dir: str = "reports",
) -> str:
    """Generate SARIF-style JSON review report and Markdown PR review summary."""
    scan = json.loads(findings_json)
    gate = json.loads(gate_json)
    out = _resolve_path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    sarif_report = {
        "version": "2.1.0",
        "tool": {"name": "SentinelPR-MCP", "version": "1.0.0"},
        "pr_id": pr_id,
        "diff_path": diff_path,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "merge_gate": gate,
        "counts": scan.get("counts", {}),
        "inline_comments": [
            {
                "file": f["file"],
                "line": f["line"],
                "severity": f["severity"],
                "cwe": f["cwe"],
                "body": f"[{f['severity']} · {f['cwe']}] {f['message']} Suggested fix: {f['remediation']}",
            }
            for f in scan.get("findings", [])
        ],
        "results": scan.get("findings", []),
    }

    json_path = out / "review_report.json"
    json_path.write_text(json.dumps(sarif_report, indent=2), encoding="utf-8")

    md_lines = [
        f"# SentinelPR Security Review — {pr_id}",
        f"- **Merge Decision:** `{gate['decision']}` ({gate['gate_status']})",
        f"- **Security Audit Score:** `{gate['audit_score']}/100`",
        f"- **Total Findings:** `{gate['total_findings']}` (Blocking: `{gate['blocking_count']}`)",
        "",
    ]
    if scan.get("findings"):
        md_lines.append("| Severity | CWE | Location | Finding | Suggested Fix |")
        md_lines.append("|---|---|---|---|---|")
        for f in scan["findings"]:
            md_lines.append(
                f"| {f['severity']} | {f['cwe']} | {f['file']}:{f['line']} | {f['message']} | {f['remediation']} |"
            )
    else:
        md_lines.append("All static-analysis checks passed. Ready to merge.")

    md_path = out / "pr_review_summary.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return json.dumps({
        "pr_id": pr_id,
        "report_json": str(json_path.relative_to(BASE_DIR)) if json_path.is_relative_to(BASE_DIR) else str(json_path),
        "summary_md": str(md_path.relative_to(BASE_DIR)) if md_path.is_relative_to(BASE_DIR) else str(md_path),
        "inline_comment_count": len(sarif_report["inline_comments"]),
        "decision": gate["decision"],
    }, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
