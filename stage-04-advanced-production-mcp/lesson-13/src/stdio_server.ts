import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { createReleaseGateServer } from "./release_gate.js";

async function main() {
  const server = createReleaseGateServer();
  const transport = new StdioServerTransport();
  await server.connect(transport);
  // Always log diagnostics to stderr — stdout is reserved for JSON-RPC frames!
  console.error("[release-gate] STDIO MCP server ready on stdin/stdout");
}

main().catch((err) => {
  console.error("[release-gate] Fatal STDIO error:", err);
  process.exit(1);
});
