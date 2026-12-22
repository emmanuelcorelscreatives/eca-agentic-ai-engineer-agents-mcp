"""OAuth 2.1 / Bearer Token Auth & Scoped Permission Enforcement for Remote MCP."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass
from typing import Iterable

DEFAULT_SECRET = "dev-demo-secret-replace-in-prod"


def get_signing_secret() -> bytes:
    return os.environ.get("MCP_SIGNING_SECRET", DEFAULT_SECRET).encode("utf-8")


@dataclass(frozen=True)
class TokenClaims:
    sub: str
    scopes: tuple[str, ...]
    exp: int


class AuthError(Exception):
    def __init__(self, status: int, code: str, detail: str, www_auth: str):
        super().__init__(detail)
        self.status = status
        self.code = code
        self.detail = detail
        self.www_auth = www_auth


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    pad = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + pad)


def mint_token(sub: str, scopes: Iterable[str], ttl_sec: int = 3600) -> str:
    """Mint an HMAC-SHA256 signed JWT-style Bearer token with explicit scopes."""
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload_obj = {
        "sub": sub,
        "scope": " ".join(scopes),
        "exp": int(time.time()) + ttl_sec,
    }
    payload = _b64url_encode(json.dumps(payload_obj, separators=(",", ":")).encode())
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url_encode(hmac.new(get_signing_secret(), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def verify_bearer_token(auth_header: str | None, resource_metadata_url: str) -> TokenClaims:
    """Validate Authorization: Bearer <token>; raise 401 AuthError on any failure."""
    challenge = f'Bearer realm="prod-deploy-mcp", resource_metadata="{resource_metadata_url}"'
    if not auth_header or not auth_header.startswith("Bearer "):
        raise AuthError(401, "missing_token", "Authorization: Bearer token required", challenge)

    token = auth_header.removeprefix("Bearer ").strip()
    parts = token.split(".")
    if len(parts) != 3:
        raise AuthError(401, "invalid_token", "Malformed Bearer token", challenge)

    header_b64, payload_b64, sig_b64 = parts
    expected_sig = _b64url_encode(
        hmac.new(get_signing_secret(), f"{header_b64}.{payload_b64}".encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(sig_b64, expected_sig):
        raise AuthError(401, "invalid_signature", "Token signature verification failed", challenge)

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise AuthError(401, "invalid_payload", f"Corrupt token payload: {exc}", challenge) from exc

    exp = int(payload.get("exp", 0))
    if exp < int(time.time()):
        raise AuthError(401, "token_expired", "Bearer token has expired", challenge)

    sub = str(payload.get("sub", "")).strip()
    scopes = tuple(s for s in str(payload.get("scope", "")).split() if s)
    if not sub:
        raise AuthError(401, "invalid_subject", "Token missing subject claim", challenge)
    return TokenClaims(sub=sub, scopes=scopes, exp=exp)


def require_scope(claims: TokenClaims, required_scope: str) -> None:
    """Enforce least-privilege tool scopes; raise 403 AuthError when missing."""
    if required_scope not in claims.scopes:
        raise AuthError(
            status=403,
            code="insufficient_scope",
            detail=f"Scope '{required_scope}' required; token has {list(claims.scopes)}",
            www_auth=f'Bearer error="insufficient_scope", scope="{required_scope}"',
        )


def build_protected_resource_metadata(base_url: str) -> dict:
    """RFC 9728 / MCP Authorization protected-resource discovery document."""
    base = base_url.rstrip("/")
    return {
        "resource": f"{base}/mcp",
        "authorization_servers": [f"{base}/oauth"],
        "bearer_methods_supported": ["header"],
        "scopes_supported": ["mcp:read", "mcp:write"],
        "resource_name": "prod-deploy-mcp",
    }


def mint_demo_tokens() -> dict[str, str]:
    """Mint a read-only token (mcp:read) and an admin token (mcp:read mcp:write)."""
    return {
        "readonly": mint_token("analyst-readonly", ["mcp:read"]),
        "admin": mint_token("ops-admin", ["mcp:read", "mcp:write"]),
    }
