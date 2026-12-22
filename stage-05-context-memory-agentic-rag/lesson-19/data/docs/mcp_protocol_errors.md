id: DOC-02
title: MCP Server Error Code Reference (MCP-E-301, MCP-E-429, MCP-E-503)
category: API Spec
tags: mcp, protocol, errors, mcp-e-301, mcp-e-429, rate-limit

Production Model Context Protocol (MCP) servers return structured error codes for client recovery:
- MCP-E-301: Invalid Tool Schema or missing required JSON parameter. Validate input against the tool inputSchema before retrying.
- MCP-E-429: Per-Tenant Rate Limit Exceeded. Honor the Retry-After header and apply exponential backoff with jitter.
- MCP-E-503: Transport Handshake Timeout during Streamable HTTP initialization. Verify bearer token scope and upstream health.
