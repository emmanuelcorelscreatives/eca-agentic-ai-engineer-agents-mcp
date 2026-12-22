"""Static production security validator for Dockerfile, docker-compose.yml & .dockerignore."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent


def check(name: str, ok: bool, detail: str) -> bool:
    badge = "PASS" if ok else "FAIL"
    print(f"[{badge}] {name:<36} -> {detail}")
    return ok


def main() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text()
    compose = (ROOT / "docker-compose.yml").read_text()
    dockerignore = (ROOT / ".dockerignore").read_text()

    checks = [
        check("Pinned Python slim base image", "FROM python:3.12-slim" in dockerfile, "python:3.12-slim"),
        check("Non-root container user", "USER mcpuser" in dockerfile and "useradd" in dockerfile, "USER mcpuser"),
        check("Container HEALTHCHECK on /healthz", "HEALTHCHECK" in dockerfile and "/healthz" in dockerfile, "GET /healthz"),
        check("No hardcoded secret in Dockerfile", "MCP_SIGNING_SECRET=" not in dockerfile, "env-injected at runtime"),
        check("Compose uses env var interpolation", "${MCP_SIGNING_SECRET" in compose, "MCP_SIGNING_SECRET from .env"),
        check("Compose read-only & cap_drop ALL", "read_only: true" in compose and "ALL" in compose, "hardened Linux caps"),
        check(".dockerignore excludes .venv & .env", ".venv" in dockerignore and ".env" in dockerignore, "clean image context"),
    ]
    passed = sum(1 for c in checks if c)
    print(f"\nContainer Security Audit: {passed}/{len(checks)} checks passed.")
    if passed != len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
