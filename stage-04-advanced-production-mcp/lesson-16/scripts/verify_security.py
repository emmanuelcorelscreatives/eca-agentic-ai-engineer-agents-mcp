"""End-to-end verification of OAuth Bearer Auth (401), Scopes (403), and Rate Limiting (429)."""

from __future__ import annotations

import json
import os
import sys
import httpx

BASE_URL = os.environ.get("MCP_BASE_URL", "http://127.0.0.1:3016")


def call_mcp(client: httpx.Client, tool: str, token: str | None = None) -> httpx.Response:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return client.post(
        f"{BASE_URL}/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": {"service": "api-gateway", "reason": "canary regression"}},
        },
    )


def main() -> None:
    with httpx.Client(timeout=10.0) as client:
        client.post(f"{BASE_URL}/api/reset-limits")

        print("=== 1. Health & OAuth Protected Resource Discovery ===")
        h = client.get(f"{BASE_URL}/healthz")
        print(f"GET /healthz -> {h.status_code} {h.json()}")
        assert h.status_code == 200

        m = client.get(f"{BASE_URL}/.well-known/oauth-protected-resource")
        print(f"GET /.well-known/oauth-protected-resource -> {m.status_code}")
        print(json.dumps(m.json(), indent=2))
        assert m.status_code == 200

        tokens = client.get(f"{BASE_URL}/api/demo-tokens").json()
        readonly_tok = tokens["readonly"]
        admin_tok = tokens["admin"]

        print("\n=== 2. Unauthenticated Request -> Expect 401 ===")
        r401 = call_mcp(client, "get_deployment_status", token=None)
        print(f"POST /mcp (no token) -> {r401.status_code}")
        print(f"  WWW-Authenticate: {r401.headers.get('www-authenticate')}")
        print(f"  Body: {r401.json()}")
        assert r401.status_code == 401

        print("\n=== 3. Scoped Permissions: Read-Only Token (mcp:read) ===")
        r_read = call_mcp(client, "get_deployment_status", token=readonly_tok)
        print(f"get_deployment_status (readonly) -> {r_read.status_code} | X-RateLimit-Remaining={r_read.headers.get('x-ratelimit-remaining')}")
        print(f"  Result: {r_read.json()['result']['content'][0]['text']}")
        assert r_read.status_code == 200

        r403 = call_mcp(client, "trigger_rollback", token=readonly_tok)
        print(f"trigger_rollback (readonly)      -> {r403.status_code} | WWW-Authenticate={r403.headers.get('www-authenticate')}")
        print(f"  Body: {r403.json()}")
        assert r403.status_code == 403

        print("\n=== 4. Admin Token (mcp:read mcp:write) -> Rollback Allowed ===")
        r_admin = call_mcp(client, "trigger_rollback", token=admin_tok)
        print(f"trigger_rollback (admin)         -> {r_admin.status_code} | X-RateLimit-Remaining={r_admin.headers.get('x-ratelimit-remaining')}")
        print(f"  Result: {r_admin.json()['result']['content'][0]['text']}")
        assert r_admin.status_code == 200

        print("\n=== 5. Sliding-Window Rate Limiter Burst (5 req / 60s) ===")
        client.post(f"{BASE_URL}/api/reset-limits")
        for i in range(1, 7):
            rb = call_mcp(client, "get_deployment_status", token=readonly_tok)
            rem = rb.headers.get("x-ratelimit-remaining")
            ra = rb.headers.get("retry-after", "-")
            print(f"  Burst #{i}: HTTP {rb.status_code} | X-RateLimit-Remaining={rem} | Retry-After={ra}")
            if i <= 5:
                assert rb.status_code == 200
            else:
                assert rb.status_code == 429

        print("\nALL PRODUCTION SECURITY CHECKS PASSED (401, 200, 403, 200, 429).")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"VERIFICATION FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
