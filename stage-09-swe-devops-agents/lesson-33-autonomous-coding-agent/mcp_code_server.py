#!/usr/bin/env python3
"""CodeMedic 4-Tool MCP Codebase & Self-Repair Server over stdio.

Tools:
  1. search_codebase(query, glob)                - Regex workspace search returning file:line:text
  2. read_file_lines(path, start, end)           - Scoped line-range reader (max 60 lines)
  3. apply_unified_diff(path, old, new, dry_run) - Atomic patcher with diff & rollback snapshot
  4. run_pytest_suite(target_path)               - Isolated pytest runner with structured pass/fail report
"""

from __future__ import annotations

import difflib
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

WORKSPACE_ROOT = (Path(__file__).resolve().parent / "target_repo").resolve()
SNAPSHOT_DIR = (Path(__file__).resolve().parent / ".snapshots").resolve()
FORBIDDEN_NAMES = {".env", "id_rsa", "id_ed25519", "passwd", "shadow"}
MAX_READ_SPAN = 60

mcp = MCPServer("codemedic-codebase-server")


def resolve_safe_path(rel_path: str) -> Path:
    """Enforce strict workspace path confinement inside target_repo/."""
    candidate = (WORKSPACE_ROOT / rel_path).resolve()
    try:
        candidate.relative_to(WORKSPACE_ROOT)
    except ValueError as exc:
        raise PermissionError(
            f"PATH_CONFINEMENT_DENIED: '{rel_path}' escapes workspace '{WORKSPACE_ROOT.name}'"
        ) from exc
    if candidate.name in FORBIDDEN_NAMES:
        raise PermissionError(
            f"FORBIDDEN_FILE_DENIED: access to '{candidate.name}' is blocked"
        )
    return candidate


def save_snapshot(target: Path) -> str:
    """Save a rollback snapshot of target before applying a patch."""
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    snap_id = f"{target.name}-{uuid.uuid4().hex[:8]}"
    snap_meta = {
        "snapshot_id": snap_id,
        "path": str(target.relative_to(WORKSPACE_ROOT)),
        "content": target.read_text(encoding="utf-8"),
    }
    (SNAPSHOT_DIR / f"{snap_id}.json").write_text(
        json.dumps(snap_meta, indent=2), encoding="utf-8"
    )
    return snap_id


def rollback_snapshot(snapshot_id: str) -> dict[str, Any]:
    """Restore a file from a previously saved rollback snapshot."""
    snap_file = SNAPSHOT_DIR / f"{snapshot_id}.json"
    if not snap_file.exists():
        return {"ok": False, "error": f"SNAPSHOT_NOT_FOUND: {snapshot_id}"}
    meta = json.loads(snap_file.read_text(encoding="utf-8"))
    target = resolve_safe_path(meta["path"])
    target.write_text(meta["content"], encoding="utf-8")
    return {"ok": True, "restored_path": meta["path"], "snapshot_id": snapshot_id}


def _search_codebase_impl(query: str, glob: str = "*.py") -> dict[str, Any]:
    pattern = re.compile(query)
    matches: list[dict[str, Any]] = []
    for file_path in sorted(WORKSPACE_ROOT.rglob(glob)):
        if not file_path.is_file():
            continue
        rel = str(file_path.relative_to(WORKSPACE_ROOT))
        for lineno, line in enumerate(
            file_path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if pattern.search(line):
                matches.append(
                    {
                        "file": rel,
                        "line": lineno,
                        "text": line.strip(),
                        "ref": f"{rel}:{lineno}",
                    }
                )
    return {
        "ok": True,
        "query": query,
        "glob": glob,
        "match_count": len(matches),
        "matches": matches,
    }


def _read_file_lines_impl(
    path: str, start_line: int = 1, end_line: int = 30
) -> dict[str, Any]:
    try:
        target = resolve_safe_path(path)
    except PermissionError as err:
        return {"ok": False, "error": str(err)}
    if not target.exists():
        return {"ok": False, "error": f"FILE_NOT_FOUND: {path}"}

    all_lines = target.read_text(encoding="utf-8").splitlines()
    start = max(1, start_line)
    end = min(len(all_lines), end_line, start + MAX_READ_SPAN - 1)
    numbered = [
        {"line": i, "text": all_lines[i - 1]} for i in range(start, end + 1)
    ]
    return {
        "ok": True,
        "path": path,
        "start_line": start,
        "end_line": end,
        "total_lines": len(all_lines),
        "lines": numbered,
    }


def _apply_unified_diff_impl(
    path: str, old_block: str, new_block: str, dry_run: bool = False
) -> dict[str, Any]:
    try:
        target = resolve_safe_path(path)
    except PermissionError as err:
        return {"ok": False, "status": "BLOCKED", "error": str(err)}
    if not target.exists():
        return {"ok": False, "status": "ERROR", "error": f"FILE_NOT_FOUND: {path}"}

    original = target.read_text(encoding="utf-8")
    occurrences = original.count(old_block)
    if occurrences != 1:
        return {
            "ok": False,
            "status": "PATCH_REJECTED",
            "error": f"Expected exactly 1 occurrence of old_block, found {occurrences}",
        }

    updated = original.replace(old_block, new_block, 1)
    diff_lines = list(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
            n=2,
        )
    )
    diff_text = "".join(diff_lines)

    if dry_run:
        return {
            "ok": True,
            "status": "DRY_RUN_PREVIEW",
            "path": path,
            "diff": diff_text,
            "snapshot_id": None,
        }

    snap_id = save_snapshot(target)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(updated, encoding="utf-8")
    os.replace(tmp, target)
    return {
        "ok": True,
        "status": "APPLIED",
        "path": path,
        "diff": diff_text,
        "snapshot_id": snap_id,
    }


def _run_pytest_suite_impl(target_path: str = "test_suite.py") -> dict[str, Any]:
    try:
        target = resolve_safe_path(target_path)
    except PermissionError as err:
        return {"ok": False, "error": str(err)}

    env = {**os.environ, "PYTHONPATH": str(WORKSPACE_ROOT)}
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(target), "-v", "--tb=short", "--no-header"],
        cwd=str(WORKSPACE_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    stdout = proc.stdout
    failing_tests = re.findall(r"test_suite\.py::(test_[a-zA-Z0-9_]+)\s+FAILED", stdout)
    passing_tests = re.findall(r"test_suite\.py::(test_[a-zA-Z0-9_]+)\s+PASSED", stdout)
    passed = len(passing_tests)
    failed = len(failing_tests)

    return {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "passed": passed,
        "failed": failed,
        "total": passed + failed,
        "passing_tests": passing_tests,
        "failing_tests": failing_tests,
        "summary": f"{passed} passed, {failed} failed",
        "output": stdout.strip(),
    }


@mcp.tool()
def search_codebase(query: str, glob: str = "*.py") -> str:
    """Search target_repo files using regex and return exact file:line:text matches."""
    return json.dumps(_search_codebase_impl(query, glob))


@mcp.tool()
def read_file_lines(path: str, start_line: int = 1, end_line: int = 30) -> str:
    """Read a scoped line range from a file inside target_repo (max 60 lines)."""
    return json.dumps(_read_file_lines_impl(path, start_line, end_line))


@mcp.tool()
def apply_unified_diff(
    path: str, old_block: str, new_block: str, dry_run: bool = False
) -> str:
    """Safely preview or atomically apply a unified diff patch with rollback snapshot."""
    return json.dumps(_apply_unified_diff_impl(path, old_block, new_block, dry_run))


@mcp.tool()
def run_pytest_suite(target_path: str = "test_suite.py") -> str:
    """Run pytest inside target_repo and return structured pass/fail counts and tracebacks."""
    return json.dumps(_run_pytest_suite_impl(target_path))


if __name__ == "__main__":
    mcp.run(transport="stdio")
