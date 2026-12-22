# DOC-06: Production MCP Server Security & Tool Sandboxing
Document-ID: DOC-06

## §1.1 Transport Isolation & Least-Privilege Scopes
Local developer MCP servers run over STDIO transport; remote MCP servers require mTLS.
All newly registered MCP tools default to read-only scope until security review approves writes.
Never return raw API keys, bearer tokens, or private certificates inside MCP tool payloads.

## §2.1 Rate Limiting & Audit Telemetry
Production MCP gateways enforce a per-tool rate limit of 60 req/min per client identity.
Every MCP tools/call invocation logs tool name, argument hash, latency, and caller ID in JSON.
Tools returning unverified external content must wrap payloads with source provenance metadata.
