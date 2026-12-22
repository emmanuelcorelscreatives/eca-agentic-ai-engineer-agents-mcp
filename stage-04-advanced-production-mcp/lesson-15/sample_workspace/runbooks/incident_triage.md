# Incident Triage Runbook

## Common MCP Host Failures
- ENOENT in Claude Desktop: GUI apps do not inherit your shell PATH. Replace "uv" with the full output of "which uv".
- Silent hang on STDIO connect: A stray print() statement corrupted stdout. Route all logging to sys.stderr.
- 404 or connection refused on Streamable HTTP: Confirm the server is listening on http://127.0.0.1:3015/mcp.
