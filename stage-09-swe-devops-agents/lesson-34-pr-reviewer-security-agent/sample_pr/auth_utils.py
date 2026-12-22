"""Authentication & Audit Signature Helper (PR #142 Vulnerable Revision)."""

import subprocess


def verify_audit_signature(token_path: str) -> str:
    cmd = f"openssl dgst -sha256 {token_path}"
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return result.stdout.strip()
