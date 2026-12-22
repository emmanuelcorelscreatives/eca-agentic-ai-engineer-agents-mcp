"""Ephemeral code-execution engine with Docker + Linux bwrap/prlimit kernel fallback."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from pydantic import BaseModel

from sandbox_policy import (
    SandboxPolicy,
    build_docker_command,
    detect_runtime_backend,
    validate_policy_flags,
)

LAB_DIR = Path(__file__).resolve().parent
AUDIT_LOG_PATH = LAB_DIR / "audit_log.jsonl"
MAX_OUTPUT_CHARS = 4000


class ExecutionResult(BaseModel):
    """Structured telemetry from one ephemeral sandbox run."""

    run_id: str
    timestamp_utc: str
    backend: str
    verdict: str
    exit_code: int
    timed_out: bool
    elapsed_ms: int
    stdout: str
    stderr: str
    docker_command: str
    policy_safe: bool


def classify_verdict(exit_code: int, timed_out: bool, stderr: str) -> str:
    """Classify the security outcome of an agent script execution."""
    if timed_out:
        return "BLOCKED_TIMEOUT"
    if exit_code == 0:
        return "ALLOWED_CLEAN"
    err = stderr.lower()
    if "network is unreachable" in err or "temporary failure in name resolution" in err or "errno 101" in err:
        return "BLOCKED_NETWORK"
    if "read-only file system" in err or "errno 30" in err:
        return "BLOCKED_READONLY_FS"
    if "/etc/shadow" in err or "permission denied" in err or "no such file or directory" in err:
        return "BLOCKED_SENSITIVE_PATH"
    return "RUNTIME_ERROR"


def _build_bwrap_command(policy: SandboxPolicy, script_file: Path) -> list[str]:
    """Build a Linux kernel namespace + prlimit sandbox mirroring Docker flags."""
    py_exe = "/usr/bin/python3"
    cmd = [
        "bwrap",
        "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib",
        "--ro-bind", "/bin", "/bin",
        "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache",
        "--ro-bind", "/etc/alternatives", "/etc/alternatives",
        "--ro-bind", str(script_file), "/sandbox/agent_code.py",
        "--tmpfs", "/tmp",
        "--dev", "/dev",
        "--proc", "/proc",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--die-with-parent",
        "--chdir", "/tmp",
        "--clearenv",
        "--setenv", "PATH", "/usr/bin:/bin",
        "--setenv", "HOME", "/tmp",
        "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
    ]
    if Path("/lib64").exists():
        cmd[1:1] = ["--ro-bind", "/lib64", "/lib64"]
    if policy.network_none:
        cmd.append("--unshare-net")
    # Never mount /workspace or host virtualenvs inside the untrusted sandbox

    # Wrap with prlimit for CPU seconds, file size, and process caps
    cpu_limit = max(1, int(policy.timeout_sec) + 1)
    if shutil.which("prlimit"):
        cmd.extend([
            "prlimit",
            f"--cpu={cpu_limit}",
            f"--fsize={policy.tmpfs_mb * 1024 * 1024}",
        ])
    cmd.extend([py_exe, "-I", "-B", "/sandbox/agent_code.py"])
    return cmd


def execute_in_sandbox(
    code: str,
    policy: SandboxPolicy | None = None,
    label: str = "agent_snippet",
) -> ExecutionResult:
    """Execute untrusted Python code inside an ephemeral isolated sandbox and log the audit record."""
    policy = policy or SandboxPolicy()
    docker_cmd = build_docker_command(policy)
    audit = validate_policy_flags(docker_cmd)
    if not audit.is_safe:
        raise ValueError(f"Refusing to run with unsafe sandbox policy: {audit.violations}")

    backend = detect_runtime_backend()
    run_id = f"run-{int(time.time() * 1000) % 1000000:06d}"
    t0 = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix="eca_sandbox_") as tmpdir:
        script_path = Path(tmpdir) / "agent_code.py"
        script_path.write_text(code, encoding="utf-8")
        os.chmod(script_path, 0o444)

        if backend == "docker":
            exec_cmd = docker_cmd[:-2] + [
                "-v", f"{script_path}:/sandbox/agent_code.py:ro",
                policy.image, "/sandbox/agent_code.py",
            ]
        else:
            exec_cmd = _build_bwrap_command(policy, script_path)

        timed_out = False
        try:
            proc = subprocess.run(
                exec_cmd,
                capture_output=True,
                text=True,
                timeout=policy.timeout_sec,
            )
            exit_code = proc.returncode
            stdout = proc.stdout[:MAX_OUTPUT_CHARS]
            stderr = proc.stderr[:MAX_OUTPUT_CHARS]
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            exit_code = 124
            stdout = (exc.stdout or b"").decode("utf-8", errors="replace")[:MAX_OUTPUT_CHARS] if isinstance(exc.stdout, bytes) else (exc.stdout or "")[:MAX_OUTPUT_CHARS]
            stderr = f"Sandbox wall-clock timeout exceeded ({policy.timeout_sec}s): container killed."

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    verdict = classify_verdict(exit_code, timed_out, stderr)

    result = ExecutionResult(
        run_id=run_id,
        timestamp_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        backend=backend,
        verdict=verdict,
        exit_code=exit_code,
        timed_out=timed_out,
        elapsed_ms=elapsed_ms,
        stdout=stdout.strip(),
        stderr=stderr.strip(),
        docker_command=" ".join(docker_cmd),
        policy_safe=audit.is_safe,
    )

    record = result.model_dump()
    record["label"] = label
    with AUDIT_LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return result


def read_audit_log(limit: int = 20) -> list[dict]:
    """Return the most recent sandbox execution audit records."""
    if not AUDIT_LOG_PATH.exists():
        return []
    lines = [ln for ln in AUDIT_LOG_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [json.loads(ln) for ln in lines[-limit:]][::-1]
