interface McpToolCall {
  jsonrpc: "2.0";
  id: number;
  method: "tools/call";
  params: {
    name: string;
    arguments: Record<string, string>;
  };
}

const sampleCall: McpToolCall = {
  jsonrpc: "2.0",
  id: 1,
  method: "tools/call",
  params: {
    name: "search_orders",
    arguments: { query: "ergonomic keyboard" },
  },
};

console.log("Node Runtime   :", process.version);
console.log("MCP JSON-RPC   :", JSON.stringify(sampleCall));
console.log("STATUS         : TypeScript MCP Lab READY");
