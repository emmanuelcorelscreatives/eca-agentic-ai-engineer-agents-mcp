#!/usr/bin/env python3
"""Minimal, zero-dependency MCP Server speaking real JSON-RPC 2.0 over STDIO.
Emmanuel Corels Academy — Agentic AI Engineer, Lesson 9.
"""

import json
import sys
from typing import Any

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "eca-ops-mcp-server", "version": "1.0.0"}

SERVICES = {
    "payments-api": {"status": "healthy", "latency_ms": 42, "region": "us-east-1", "uptime_pct": 99.98},
    "auth-gateway": {"status": "healthy", "latency_ms": 19, "region": "us-east-1", "uptime_pct": 99.99},
    "search-index": {"status": "degraded", "latency_ms": 318, "region": "eu-west-1", "uptime_pct": 98.40},
}

USD_RATES = {"EUR": 0.92, "GBP": 0.79, "NGN": 1540.0, "JPY": 151.5}

TOOLS = [
    {
        "name": "get_service_status",
        "description": "Return real-time operational health, latency, and region for an internal service.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "service": {"type": "string", "description": "Service name, e.g. payments-api"}
            },
            "required": ["service"],
        },
    },
    {
        "name": "convert_currency_usd",
        "description": "Convert a USD amount into EUR, GBP, NGN, or JPY using deterministic reference rates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "amount_usd": {"type": "number", "description": "Amount in US dollars"},
                "target": {"type": "string", "enum": ["EUR", "GBP", "NGN", "JPY"]},
            },
            "required": ["amount_usd", "target"],
        },
    },
]

RESOURCES = [
    {
        "uri": "eca://runbook/mcp-checklist",
        "name": "MCP Production Checklist",
        "mimeType": "text/plain",
        "description": "Core transport, schema validation, and security boundaries for MCP servers.",
    }
]

PROMPTS = [
    {
        "name": "triage_service_alert",
        "description": "Structured incident triage prompt for degraded production services.",
        "arguments": [{"name": "service", "required": True}],
    }
]


def ok(req_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def err(req_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_request(msg: dict) -> dict | None:
    req_id = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    # Notifications have no 'id' and MUST NOT return a response frame
    if req_id is None and method.startswith("notifications/"):
        return None

    if method == "initialize":
        return ok(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"subscribe": False},
                "prompts": {"listChanged": False},
            },
            "serverInfo": SERVER_INFO,
        })

    if method == "tools/list":
        return ok(req_id, {"tools": TOOLS})

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name == "get_service_status":
            svc = str(args.get("service", ""))
            if svc not in SERVICES:
                return err(req_id, -32602, f"Unknown service: {svc}")
            payload = {"service": svc, **SERVICES[svc]}
            return ok(req_id, {
                "content": [{"type": "text", "text": json.dumps(payload)}],
                "isError": False,
            })
        if name == "convert_currency_usd":
            amt = float(args.get("amount_usd", 0))
            tgt = str(args.get("target", "")).upper()
            if tgt not in USD_RATES:
                return err(req_id, -32602, f"Unsupported currency: {tgt}")
            converted = round(amt * USD_RATES[tgt], 2)
            payload = {"amount_usd": amt, "target": tgt, "converted": converted, "rate": USD_RATES[tgt]}
            return ok(req_id, {
                "content": [{"type": "text", "text": json.dumps(payload)}],
                "isError": False,
            })
        return err(req_id, -32602, f"Unknown tool: {name}")

    if method == "resources/list":
        return ok(req_id, {"resources": RESOURCES})

    if method == "prompts/list":
        return ok(req_id, {"prompts": PROMPTS})

    return err(req_id, -32601, f"Method not found: {method}")


def main() -> None:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = err(None, -32700, f"Parse error: {exc}")
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_request(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
