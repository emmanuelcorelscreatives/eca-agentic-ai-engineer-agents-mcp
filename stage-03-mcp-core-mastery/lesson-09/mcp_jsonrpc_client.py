#!/usr/bin/env python3
"""Minimal MCP Host + Client over STDIO demonstrating the full JSON-RPC 2.0 lifecycle.
Emmanuel Corels Academy — Agentic AI Engineer, Lesson 9.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

SERVER = Path(__file__).resolve().parent / "mcp_jsonrpc_server.py"


def send_rpc(proc: subprocess.Popen, frame: dict, expect_reply: bool = True):
    raw_req = json.dumps(frame)
    req_bytes = len(raw_req.encode("utf-8"))
    print(f"--> TX ({req_bytes} bytes): {raw_req}", flush=True)
    t0 = time.perf_counter()
    assert proc.stdin is not None and proc.stdout is not None
    proc.stdin.write(raw_req + "\n")
    proc.stdin.flush()
    if not expect_reply:
        print("    (one-way notification — no response expected)\n", flush=True)
        return None
    raw_resp = proc.stdout.readline().strip()
    dt_ms = (time.perf_counter() - t0) * 1000.0
    resp_bytes = len(raw_resp.encode("utf-8"))
    resp = json.loads(raw_resp)
    print(f"<-- RX ({resp_bytes} bytes, {dt_ms:.2f} ms): {raw_resp}\n", flush=True)
    return resp


def main() -> None:
    print("=== MCP STDIO Host & Client — JSON-RPC 2.0 Wire Trace ===\n", flush=True)
    proc = subprocess.Popen(
        [sys.executable, str(SERVER)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    try:
        # 1. Capability handshake
        send_rpc(proc, {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "clientInfo": {"name": "eca-cli-host", "version": "1.0.0"},
                "capabilities": {},
            },
        })

        # 2. Client initialized notification (no id)
        send_rpc(proc, {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
        }, expect_reply=False)

        # 3. Discover available tools
        tools_resp = send_rpc(proc, {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
        })
        tool_names = [t["name"] for t in tools_resp["result"]["tools"]]
        print(f"[Client] Discovered {len(tool_names)} tools: {', '.join(tool_names)}\n", flush=True)

        # 4. Call get_service_status tool
        call_resp = send_rpc(proc, {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "get_service_status", "arguments": {"service": "payments-api"}},
        })
        text_out = call_resp["result"]["content"][0]["text"]
        print(f"[Client] Structured tool output: {text_out}\n", flush=True)

        # 5. Discover resources
        send_rpc(proc, {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "resources/list",
        })

        # 6. Verify JSON-RPC 2.0 error handling (-32601 Method not found)
        send_rpc(proc, {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/nonexistent",
        })
    finally:
        if proc.stdin:
            proc.stdin.close()
        proc.wait(timeout=5)
    print("=== Session Closed Cleanly (exit 0) ===", flush=True)


if __name__ == "__main__":
    main()
