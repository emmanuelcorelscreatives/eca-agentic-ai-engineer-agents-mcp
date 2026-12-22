"""Automated verification suite for CodeMedic (8 comprehensive tests)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

LAB_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB_DIR))

from coding_agent import run_self_repair
from mcp_code_server import (
    _apply_unified_diff_impl,
    _read_file_lines_impl,
    _run_pytest_suite_impl,
    _search_codebase_impl,
    rollback_snapshot,
)
from reset_bugs import reset_target_repo


@pytest.fixture(autouse=True)
def clean_target_repo():
    reset_target_repo()
    yield
    reset_target_repo()


def test_search_codebase_finds_exact_lines():
    res = _search_codebase_impl("max_requests", "*.py")
    assert res["ok"] is True
    assert res["match_count"] >= 3
    refs = {m["ref"] for m in res["matches"]}
    assert any(r.startswith("rate_limiter.py:") for r in refs)


def test_read_file_lines_scoped_and_numbered():
    res = _read_file_lines_impl("billing.py", start_line=18, end_line=30)
    assert res["ok"] is True
    assert res["start_line"] == 18
    assert res["end_line"] == 30
    assert len(res["lines"]) == 13
    assert res["lines"][0]["line"] == 18


def test_apply_unified_diff_dry_run_and_apply():
    old = "        if len(bucket) > self.max_requests:"
    new = "        if len(bucket) >= self.max_requests:"
    preview = _apply_unified_diff_impl("rate_limiter.py", old, new, dry_run=True)
    assert preview["ok"] is True
    assert preview["status"] == "DRY_RUN_PREVIEW"
    assert "-        if len(bucket) > self.max_requests:" in preview["diff"]
    assert "+        if len(bucket) >= self.max_requests:" in preview["diff"]

    applied = _apply_unified_diff_impl("rate_limiter.py", old, new, dry_run=False)
    assert applied["ok"] is True
    assert applied["status"] == "APPLIED"
    assert applied["snapshot_id"] is not None


def test_rollback_restores_original_file():
    old = "        if len(bucket) > self.max_requests:"
    new = "        if len(bucket) >= self.max_requests:"
    applied = _apply_unified_diff_impl("rate_limiter.py", old, new, dry_run=False)
    snap_id = applied["snapshot_id"]
    restored = rollback_snapshot(snap_id)
    assert restored["ok"] is True
    content = (LAB_DIR / "target_repo" / "rate_limiter.py").read_text(encoding="utf-8")
    assert old in content


def test_path_traversal_denied():
    res = _apply_unified_diff_impl("../../etc/passwd", "root", "bad", dry_run=False)
    assert res["ok"] is False
    assert res["status"] == "BLOCKED"
    assert "PATH_CONFINEMENT_DENIED" in res["error"]


def test_pytest_runner_detects_initial_failures():
    res = _run_pytest_suite_impl("test_suite.py")
    assert res["ok"] is False
    assert res["passed"] == 4
    assert res["failed"] == 2
    assert "test_rate_limit_blocks_exact_boundary" in res["failing_tests"]
    assert "test_pro_tier_boundary_invoice" in res["failing_tests"]


def test_mcp_stdio_round_trip_lists_four_tools():
    async def _check():
        params = StdioServerParameters(
            command=sys.executable,
            args=[str(LAB_DIR / "mcp_code_server.py")],
        )
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                tools = await session.list_tools()
                return {t.name for t in tools.tools}

    names = asyncio.run(_check())
    assert names == {
        "search_codebase",
        "read_file_lines",
        "apply_unified_diff",
        "run_pytest_suite",
    }


def test_end_to_end_self_repair_loop_reaches_six_of_six():
    summary = asyncio.run(run_self_repair(verbose=False))
    assert summary["baseline"]["passed"] == 4
    assert summary["baseline"]["failed"] == 2
    assert summary["final"]["passed"] == 6
    assert summary["final"]["failed"] == 0
    assert len(summary["diffs"]) == 2
    assert summary["guardrail_events"][0]["status"] == "BLOCKED"
