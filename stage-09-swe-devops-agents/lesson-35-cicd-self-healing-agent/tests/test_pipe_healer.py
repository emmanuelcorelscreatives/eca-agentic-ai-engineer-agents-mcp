"""8 deterministic pytest tests for PipeHealer CI/CD Diagnostics & Self-Healing Agent."""

import asyncio
import json

import pytest

from mcp_cicd_server import (
    LAB_DIR,
    REPO_DIR,
    apply_and_rerun_pipeline,
    create_snapshot,
    inspect_failed_job,
    propose_pipeline_fix,
    record_incident_postmortem,
    reset_pipeline_repo,
    rollback_snapshot,
    run_local_ci_stages,
)
from pipe_healer_agent import run_pipe_healer


@pytest.fixture(autouse=True)
def _reset_repo():
    reset_pipeline_repo()
    yield
    reset_pipeline_repo()


def test_01_baseline_pipeline_fails_all_three_stages():
    res = run_local_ci_stages()
    assert res["build_id"] == "408"
    assert res["overall_status"] == "FAILED"
    assert res["stages_passed"] == 0
    assert res["stages_total"] == 3
    codes = [s["error_code"] for s in res["stages"]]
    assert codes == ["DEPENDENCY_CONFLICT", "MISSING_CI_ENV", "TIMEOUT_MISCONFIG"]


def test_02_inspect_failed_job_classifies_all_three_root_causes():
    diag = inspect_failed_job("408")
    assert diag["failed_stage_count"] == 3
    assert diag["root_causes"] == [
        "DEPENDENCY_CONFLICT",
        "MISSING_CI_ENV",
        "TIMEOUT_MISCONFIG",
    ]
    exit_codes = {f["stage"]: f["exit_code"] for f in diag["findings"]}
    assert exit_codes == {"install-and-lint": 1, "unit-tests": 1, "package-verify": 124}


def test_03_path_confinement_blocks_traversal_outside_workspace():
    with pytest.raises(ValueError, match="PATH_CONFINEMENT_VIOLATION"):
        propose_pipeline_fix("408", target_file="../../etc/passwd")


def test_04_allowlist_blocks_edits_to_application_source_code():
    with pytest.raises(ValueError, match="ALLOWLIST_VIOLATION"):
        propose_pipeline_fix("408", target_file="app/billing.py")


def test_05_propose_pipeline_fix_generates_bounded_patches_and_snapshot():
    prop = propose_pipeline_fix("408", target_file="all")
    assert prop["patch_count"] == 3
    assert prop["snapshot_id"].startswith("snap_build_408_")
    assert prop["allowlisted_files"] == ["ci_pipeline.yaml", "requirements.lock"]


def test_06_atomic_snapshot_and_rollback_restore_original_files():
    snap = create_snapshot("test_rb")
    (REPO_DIR / "requirements.lock").write_text("pydantic==2.9.2\n", encoding="utf-8")
    assert "pydantic==2.9.2" in (REPO_DIR / "requirements.lock").read_text(encoding="utf-8")

    rb = rollback_snapshot(snap["snapshot_id"])
    assert rb["status"] == "ROLLED_BACK"
    assert "pydantic==1.10.0" in (REPO_DIR / "requirements.lock").read_text(encoding="utf-8")


def test_07_end_to_end_self_healing_flips_build_408_to_409_green():
    state = asyncio.run(run_pipe_healer(reset_first=True))
    assert state["baseline"]["overall_status"] == "FAILED"
    assert state["baseline"]["stages_passed"] == 0
    assert state["healed"]["build_id"] == "409"
    assert state["healed"]["overall_status"] == "GREEN"
    assert state["healed"]["stages_passed"] == 3
    assert state["healed"]["stages_total"] == 3


def test_08_incident_postmortem_writes_json_and_markdown_artifacts():
    prop = propose_pipeline_fix("408")
    apply_and_rerun_pipeline(snapshot_id=prop["snapshot_id"], apply_fixes=True)
    pm = record_incident_postmortem("408", "409", snapshot_id=prop["snapshot_id"], mttr_seconds=1.25)
    json_file = LAB_DIR / pm["json_path"]
    md_file = LAB_DIR / pm["markdown_path"]
    assert json_file.exists() and md_file.exists()
    data = json.loads(json_file.read_text(encoding="utf-8"))
    assert data["incident_id"] == "INC-CICD-408"
    assert data["rollback_snapshot_id"] == prop["snapshot_id"]
    assert data["status"] == "RESOLVED_GREEN"
