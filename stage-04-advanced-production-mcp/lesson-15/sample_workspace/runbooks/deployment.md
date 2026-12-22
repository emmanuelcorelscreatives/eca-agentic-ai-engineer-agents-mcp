# Production Deployment Runbook

## Pre-Flight Checks
- Confirm api-gateway and auth-worker return healthy status before traffic shift.
- Verify MCP STDIO servers log strictly to stderr so JSON-RPC stdout framing never breaks.
- Verify Claude Desktop configs use absolute binary paths (e.g., /usr/local/bin/uv) to avoid ENOENT errors.

## Rollback Procedure
- Drain mcp-proxy on port 3015 if p95 latency exceeds 120ms.
- Revert to the previous container digest and re-run check_service_health.
