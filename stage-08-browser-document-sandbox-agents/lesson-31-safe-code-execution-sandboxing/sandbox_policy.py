"""Hardened Docker sandbox policy builder and validator (Stage 8, Lesson 31)."""

from __future__ import annotations

import shutil
import subprocess
from typing import Literal
from pydantic import BaseModel, Field


class SandboxPolicy(BaseModel):
    """Strict resource and isolation limits for ephemeral agent code execution."""

    image: str = Field(default="eca-python-sandbox:3.12-slim")
    memory_mb: int = Field(default=128, ge=32, le=512)
    cpus: float = Field(default=0.5, ge=0.1, le=2.0)
    pids_limit: int = Field(default=64, ge=8, le=256)
    timeout_sec: float = Field(default=4.0, ge=0.5, le=15.0)
    tmpfs_mb: int = Field(default=16, ge=4, le=64)
    network_none: bool = Field(default=True)
    read_only_root: bool = Field(default=True)
    drop_all_caps: bool = Field(default=True)
    no_new_privileges: bool = Field(default=True)
    user_uid_gid: str = Field(default="65532:65532")


class PolicyValidationResult(BaseModel):
    """Result of auditing a Docker sandbox command against academy security rules."""

    is_safe: bool
    score: int
    violations: list[str]
    enforced_controls: list[str]


def build_docker_command(policy: SandboxPolicy, script_path: str = "/sandbox/agent_code.py") -> list[str]:
    """Build an ephemeral, hardened docker run command for untrusted agent code."""
    cmd = ["docker", "run", "--rm"]
    if policy.network_none:
        cmd.append("--network=none")
    if policy.read_only_root:
        cmd.append("--read-only")
    cmd.extend([
        f"--tmpfs=/tmp:rw,noexec,nosuid,size={policy.tmpfs_mb}m",
        f"--memory={policy.memory_mb}m",
        f"--cpus={policy.cpus}",
        f"--pids-limit={policy.pids_limit}",
    ])
    if policy.drop_all_caps:
        cmd.append("--cap-drop=ALL")
    if policy.no_new_privileges:
        cmd.append("--security-opt=no-new-privileges")
    cmd.extend([
        f"--user={policy.user_uid_gid}",
        policy.image,
        script_path,
    ])
    return cmd


def validate_policy_flags(docker_args: list[str]) -> PolicyValidationResult:
    """Audit a proposed docker run command and block any insecure configuration."""
    joined = " ".join(docker_args)
    violations: list[str] = []
    controls: list[str] = []

    forbidden = [
        ("--privileged", "Forbidden --privileged flag grants full host kernel access"),
        ("--network=host", "Forbidden --network=host exposes host ports and metadata APIs"),
        ("--pid=host", "Forbidden --pid=host leaks host process table"),
        ("-v /:/", "Forbidden host root bind mount exposes host filesystem"),
        ("--user=0", "Forbidden root user execution inside container"),
    ]
    for flag, reason in forbidden:
        if flag in joined:
            violations.append(reason)

    required = [
        ("--rm", "Ephemeral container auto-removal (--rm)"),
        ("--network=none", "Network namespace disabled (--network=none)"),
        ("--read-only", "Read-only root filesystem (--read-only)"),
        ("--memory=", "Hard memory ceiling (--memory)"),
        ("--cpus=", "CPU quota throttle (--cpus)"),
        ("--pids-limit=", "Fork-bomb protection (--pids-limit)"),
        ("--cap-drop=ALL", "All Linux capabilities dropped (--cap-drop=ALL)"),
        ("no-new-privileges", "Privilege escalation blocked (no-new-privileges)"),
    ]
    for token, label in required:
        if token in joined:
            controls.append(label)
        else:
            violations.append(f"Missing required control: {label}")

    score = max(0, int(round((len(controls) / len(required)) * 100)) - len(violations) * 15)
    return PolicyValidationResult(
        is_safe=len(violations) == 0,
        score=100 if len(violations) == 0 else min(score, 85),
        violations=violations,
        enforced_controls=controls,
    )


def detect_runtime_backend() -> Literal["docker", "bwrap-kernel"]:
    """Use local Docker daemon if reachable; otherwise use Linux bubblewrap kernel namespaces."""
    if shutil.which("docker"):
        try:
            probe = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if probe.returncode == 0:
                return "docker"
        except Exception:
            pass
    if shutil.which("bwrap"):
        return "bwrap-kernel"
    raise RuntimeError("Neither docker daemon nor bwrap (bubblewrap) is available on this host.")
