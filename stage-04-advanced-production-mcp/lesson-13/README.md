# Lesson 13: Building a TypeScript MCP Server & Comparing STDIO vs. Streamable HTTP Transports

**Course:** Agentic AI Engineer: The Complete AI Agents & MCP Course — **Emmanuel Corels Academy**  
**Stage 4:** Advanced & Production MCP Engineering

---

## What You Build in This Lab
A transport-agnostic **Release Readiness & Deployment Gate MCP Server** (`release-gate-server`) written in TypeScript with the official `@modelcontextprotocol/sdk`, `zod`, and `express`, running the exact same core server factory (`createReleaseGateServer()`) over **both** official MCP transports:

1. **STDIO Transport** (`src/stdio_server.ts`) — local 1:1 subprocess transport over `stdin`/`stdout` (diagnostics strictly logged to `stderr`).
2. **Streamable HTTP Transport** (`src/http_server.ts`) — networked single `/mcp` endpoint (`POST`, `GET`, `DELETE`) on `http://127.0.0.1:3013/mcp` with stateful `Mcp-Session-Id` headers, SSE streaming, CORS header exposure, and `/health`.

### Exposed MCP Capabilities
- **Tool:** `list_active_deployments` — filter active service builds by `environment` (`all`, `staging`, `production`).
- **Tool:** `check_release_readiness` — evaluate a release candidate against production gates (`>= 99.5%` test pass rate, `0` critical CVEs, `<= 0.50%` canary error rate) and return `READY` or `BLOCKED`.
- **Resource:** `release://policy/production` — Markdown production release gate policy.

---

## Quickstart

### 1. Install dependencies & typecheck
```bash
npm install
npm run typecheck
```

### 2. Test the STDIO Transport (Official MCP Inspector CLI)
```bash
npx -y @modelcontextprotocol/inspector --cli \
  --config mcp_inspector.json --server release-gate-stdio \
  --method tools/list

npx -y @modelcontextprotocol/inspector --cli \
  --config mcp_inspector.json --server release-gate-stdio \
  --method tools/call --tool-name check_release_readiness \
  --tool-arg service=payments-api --tool-arg version=v2.15.0-rc1 --tool-arg target_env=production

npx -y @modelcontextprotocol/inspector --cli \
  --config mcp_inspector.json --server release-gate-stdio \
  --method tools/call --tool-name check_release_readiness \
  --tool-arg service=auth-gateway --tool-arg version=v4.3.2-rc2 --tool-arg target_env=production

npx -y @modelcontextprotocol/inspector --cli \
  --config mcp_inspector.json --server release-gate-stdio \
  --method resources/read --uri release://policy/production
```

### 3. Run & Inspect the Streamable HTTP Transport
```bash
# Terminal 1: Start the Streamable HTTP server on http://127.0.0.1:3013/mcp
npm run http

# Terminal 2: Check health and send a raw JSON-RPC initialize request with curl
curl -s http://127.0.0.1:3013/health && echo

curl -i -s -X POST http://127.0.0.1:3013/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl-probe","version":"1.0.0"}}}'

curl -s http://127.0.0.1:3013/health && echo
```

### 4. Connect the Official MCP Inspector Web UI over Streamable HTTP
```bash
npx -y @modelcontextprotocol/inspector --config mcp_inspector.json
```
Select `release-gate-http` (`Streamable HTTP`, `http://127.0.0.1:3013/mcp`), toggle **Connect**, and test Tools, Resources, and live Protocol Messages.

---

© Emmanuel Corels Academy · [www.emmanuelcorels.com](https://www.emmanuelcorels.com)
