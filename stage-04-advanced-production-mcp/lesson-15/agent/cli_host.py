#!/usr/bin/env python3
"""Custom CLI Agent Host & Config Doctor (Lesson 15).

Parses standard .cursor/mcp.json or claude_desktop_config.json files directly,
runs host-readiness validation checks (doctor), and executes a live MCP host
handshake (initialize -> list_tools -> list_resources -> call_tool) over
STDIO or Streamable HTTP.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CLAUDE_DESKTOP_PATHS = {
    "macOS": "~/Library/Application Support/Claude/claude_desktop_config.json",
    "Windows": r"%APPDATA%\Claude\claude_desktop_config.json",
    "Linux": "~/.config/Claude/claude_desktop_config.json",
}


def resolve_placeholders(value: str, workspace_dir: Path) -> str:
    """Resolve ${workspaceFolder} and template placeholders for local testing."""
    resolved = value.replace("${workspaceFolder}", str(workspace_dir))
    resolved = resolved.replace("/ABSOLUTE/PATH/TO/mcp-host-configs-lab", str(workspace_dir))
    return resolved


def load_host_config(config_path: Path) -> dict[str, Any]:
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if "mcpServers" not in raw or not isinstance(raw["mcpServers"], dict):
        raise ValueError(f"{config_path} is missing top-level 'mcpServers' object")
    return raw


def check_stdio_stdout_clean(command: str, args: list[str], env: dict[str, str]) -> tuple[bool, str]:
    """Send a JSON-RPC initialize frame and verify stdout has zero non-JSON noise."""
    init_msg = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "eca-doctor", "version": "1.0.0"},
        },
    }) + "\n"
    full_env = {**os.environ, **env}
    proc = subprocess.Popen(
        [command, *args],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=full_env,
    )
    try:
        assert proc.stdin and proc.stdout
        proc.stdin.write(init_msg)
        proc.stdin.flush()
        first_line = proc.stdout.readline().strip()
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
        if not first_line:
            return False, "No JSON-RPC response received on stdout"
        parsed = json.loads(first_line)
        if parsed.get("jsonrpc") == "2.0" and "result" in parsed:
            srv_name = parsed["result"].get("serverInfo", {}).get("name", "unknown")
            return True, f"Clean JSON-RPC 2.0 initialize response from '{srv_name}' (0 stray stdout bytes)"
        return False, f"Unexpected JSON-RPC payload: {first_line[:120]}"
    except json.JSONDecodeError as exc:
        return False, f"Corrupted stdout (non-JSON output broke STDIO framing): {exc}"
    finally:
        if proc.poll() is None:
            proc.kill()


def check_http_endpoint(url: str) -> tuple[bool, str]:
    """Verify the Streamable HTTP /mcp endpoint responds cleanly."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "eca-doctor", "version": "1.0.0"},
        },
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    try:
        with httpx.Client(timeout=4.0) as client:
            resp = client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            return True, f"HTTP 200 OK from {url} (Streamable HTTP ready)"
        return False, f"HTTP {resp.status_code} from {url}"
    except Exception as exc:
        return False, f"Unreachable ({exc.__class__.__name__}: start server on {url})"


def run_doctor(config_path: Path, host_profile: str = "auto") -> dict[str, Any]:
    """Validate an MCP host configuration file and return structured check results."""
    data = load_host_config(config_path)
    servers = data["mcpServers"]
    results = []

    if host_profile == "auto":
        host_profile = "claude-desktop" if "claude" in config_path.name.lower() else "cursor"

    for name, cfg in servers.items():
        checks = []
        if "url" in cfg:
            url = cfg["url"]
            checks.append({
                "check": "transport_schema",
                "status": "PASS",
                "detail": f"Streamable HTTP endpoint configured: {url}",
            })
            ok, msg = check_http_endpoint(url)
            checks.append({
                "check": "http_health",
                "status": "PASS" if ok else "WARN",
                "detail": msg,
            })
        else:
            raw_cmd = cfg.get("command", "")
            raw_args = cfg.get("args", [])
            raw_env = cfg.get("env", {})

            is_abs = Path(raw_cmd).is_absolute()
            resolved_bin = raw_cmd if (is_abs and Path(raw_cmd).exists()) else (shutil.which(Path(raw_cmd).name) or "")

            if is_abs:
                checks.append({
                    "check": "absolute_binary_path",
                    "status": "PASS" if Path(raw_cmd).exists() else "WARN",
                    "detail": (
                        f"Absolute path verified: {raw_cmd}"
                        if Path(raw_cmd).exists()
                        else f"Absolute path '{raw_cmd}' not on this host (resolved local uv: {resolved_bin})"
                    ),
                })
            else:
                checks.append({
                    "check": "absolute_binary_path",
                    "status": "WARN" if host_profile == "claude-desktop" else "INFO",
                    "detail": (
                        f"Relative command '{raw_cmd}' works in shell/Cursor, but GUI hosts like Claude Desktop "
                        f"may throw ENOENT. Recommended absolute path: {resolved_bin or '/usr/local/bin/uv'}"
                    ),
                })

            resolved_args = [resolve_placeholders(str(a), PROJECT_ROOT) for a in raw_args]
            resolved_env = {k: resolve_placeholders(str(v), PROJECT_ROOT) for k, v in raw_env.items()}

            missing_dirs = [
                v for k, v in resolved_env.items()
                if k.endswith("_ROOT") and not Path(v).exists()
            ]
            checks.append({
                "check": "env_variables",
                "status": "FAIL" if missing_dirs else "PASS",
                "detail": (
                    f"Missing directory in env: {missing_dirs}"
                    if missing_dirs
                    else f"All {len(resolved_env)} env vars resolved cleanly ({', '.join(sorted(resolved_env.keys()))})"
                ),
            })

            if resolved_bin:
                ok, msg = check_stdio_stdout_clean(resolved_bin, resolved_args, resolved_env)
                checks.append({
                    "check": "stdio_stdout_cleanliness",
                    "status": "PASS" if ok else "FAIL",
                    "detail": msg,
                })
            else:
                checks.append({
                    "check": "stdio_stdout_cleanliness",
                    "status": "FAIL",
                    "detail": f"Executable '{raw_cmd}' not found on PATH",
                })

        results.append({"server": name, "transport": "streamable-http" if "url" in cfg else "stdio", "checks": checks})

    return {
        "config_file": str(config_path),
        "host_profile": host_profile,
        "claude_desktop_os_paths": CLAUDE_DESKTOP_PATHS,
        "servers": results,
    }


async def run_live_session(
    config_path: Path,
    server_name: str | None = None,
    tool_name: str = "search_runbooks",
    tool_args: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Connect as a real MCP host using the exact config file and invoke a tool."""
    data = load_host_config(config_path)
    servers = data["mcpServers"]
    chosen = server_name or next(iter(servers.keys()))
    if chosen not in servers:
        raise ValueError(f"Server '{chosen}' not found in {config_path}. Available: {list(servers.keys())}")
    cfg = servers[chosen]
    call_args = tool_args if tool_args is not None else {"query": "ENOENT"}

    async def execute_session(session: ClientSession, transport_label: str) -> dict[str, Any]:
        init = await session.initialize()
        tools_res = await session.list_tools()
        resources_res = await session.list_resources()
        tool_out = await session.call_tool(tool_name, call_args)
        text_payload = tool_out.content[0].text if tool_out.content else "{}"
        try:
            parsed_out = json.loads(text_payload)
        except json.JSONDecodeError:
            parsed_out = {"raw": text_payload}

        return {
            "config_file": config_path.name,
            "server_entry": chosen,
            "transport": transport_label,
            "server_info": {
                "name": init.serverInfo.name,
                "version": init.serverInfo.version,
                "protocol": init.protocolVersion,
            },
            "discovered_tools": [t.name for t in tools_res.tools],
            "discovered_resources": [str(r.uri) for r in resources_res.resources],
            "tool_call": {
                "name": tool_name,
                "arguments": call_args,
                "result": parsed_out,
            },
        }

    if "url" in cfg:
        url = cfg["url"]
        async with streamablehttp_client(url) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                return await execute_session(session, f"streamable-http ({url})")
    else:
        raw_cmd = cfg["command"]
        cmd = raw_cmd if Path(raw_cmd).exists() else (shutil.which(Path(raw_cmd).name) or raw_cmd)
        args = [resolve_placeholders(str(a), PROJECT_ROOT) for a in cfg.get("args", [])]
        env = {**os.environ, **{k: resolve_placeholders(str(v), PROJECT_ROOT) for k, v in cfg.get("env", {}).items()}}
        params = StdioServerParameters(command=cmd, args=args, env=env)
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                return await execute_session(session, "stdio")


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 15 Custom CLI MCP Host & Doctor")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_doc = sub.add_parser("doctor", help="Validate an MCP host config file")
    p_doc.add_argument("--config", required=True, help="Path to mcp.json or claude_desktop_config.json")
    p_doc.add_argument("--profile", default="auto", choices=["auto", "cursor", "claude-desktop", "cli"])

    p_conn = sub.add_parser("connect", help="Connect to a configured server and execute a live tool call")
    p_conn.add_argument("--config", required=True, help="Path to mcp.json or claude_desktop_config.json")
    p_conn.add_argument("--server", default=None, help="Specific server entry name under mcpServers")
    p_conn.add_argument("--tool", default="search_runbooks", help="Tool name to invoke")
    p_conn.add_argument("--args", default='{"query": "ENOENT"}', help="JSON tool arguments")

    args = parser.parse_args()
    cfg_path = Path(args.config)
    if not cfg_path.is_absolute():
        cfg_path = (PROJECT_ROOT / cfg_path).resolve()

    if args.cmd == "doctor":
        report = run_doctor(cfg_path, host_profile=args.profile)
        print(json.dumps(report, indent=2))
    elif args.cmd == "connect":
        tool_args = json.loads(args.args)
        result = asyncio.run(run_live_session(cfg_path, args.server, args.tool, tool_args))
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
