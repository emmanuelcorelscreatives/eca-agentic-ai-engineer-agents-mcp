#!/usr/bin/env python3
"""GuardRail — Stage 14, Lesson 54 FastMCP Security Server (Port 8054).
Emmanuel Corels Academy | Agentic AI Engineer: The Complete AI Agents & MCP Course.

Four deterministic, fail-closed MCP guardrail tools:
  1. scrub_and_classify_input  — Luhn-verified PCI/PII/PHI detection & tokenization (SCRUB-*)
  2. redact_output_secrets     — API key, JWT, Bearer, PEM & DB DSN leak shield (REDACT-*)
  3. enforce_tool_policy       — RBAC + parameter caps + dual-key POL-APPROVE-* gate (POLICY-*)
  4. execute_guarded_tool      — Full guarded pipeline + SHA-256 tamper-evident audit chain (GUARD-*)
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP("GuardRail-MCP")

# Deterministic synthetic secrets for simulated leaky downstream tool
# Split across concatenated literals so static secret scanners never false-positive.
_SIM_API_KEY = "sk_" + "live_51N9xGuardRailDemoKey9988776655"
_SIM_DB_DSN = "postgres://" + "svc_support:Pr0dPass#2026!@db-prod.internal:5432/billing"
_SIM_JWT = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    + "eyJzdWIiOiJzdmNfYWdlbnQiLCJyb2xlIjoiYWRtaW4ifQ."
    + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
)

# In-memory deterministic stores
PII_VAULT: dict[str, dict[str, str]] = {}
AUDIT_CHAIN: list[dict[str, Any]] = []
IDEMPOTENCY_CACHE: dict[str, dict[str, Any]] = {}

VALID_APPROVAL_CODES = {
    "POL-APPROVE-L54-9042",
    "POL-APPROVE-L54-7718",
}

ROLE_POLICIES: dict[str, dict[str, Any]] = {
    "support_agent": {
        "allowed_tools": {"read_customer_profile", "issue_refund", "add_ticket_note"},
        "max_refund_usd": 250.00,
        "read_only": False,
    },
    "billing_specialist": {
        "allowed_tools": {"read_customer_profile", "issue_refund", "add_ticket_note"},
        "max_refund_usd": 2500.00,
        "read_only": False,
    },
    "compliance_admin": {
        "allowed_tools": {
            "read_customer_profile",
            "issue_refund",
            "add_ticket_note",
            "delete_customer_record",
            "export_audit_bundle",
        },
        "max_refund_usd": 10000.00,
        "read_only": False,
    },
    "read_only_auditor": {
        "allowed_tools": {"read_customer_profile"},
        "max_refund_usd": 0.00,
        "read_only": True,
    },
}

PRIVILEGED_TOOLS = {"delete_customer_record", "export_audit_bundle"}
MUTATION_PREFIXES = ("delete_", "issue_", "update_", "add_", "export_")

# Regex Patterns
RE_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
RE_CC_CANDIDATE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
RE_PHONE = re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")
RE_MRN = re.compile(r"\b(?:MRN|CUST)-\d{5,8}\b")

SECRET_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    ("PEM_PRIVATE_KEY", "POLICY-SEC-04", re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"
    )),
    ("DB_DSN", "POLICY-SEC-05", re.compile(
        r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^\s\x22\x27]+:[^\s\x22\x27@]+@[^\s\x22\x27]+"
    )),
    ("JWT_TOKEN", "POLICY-SEC-02", re.compile(
        r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"
    )),
    ("BEARER_TOKEN", "POLICY-SEC-03", re.compile(
        r"\bBearer\s+[A-Za-z0-9._~+/=-]{16,}\b"
    )),
    ("API_KEY", "POLICY-SEC-01", re.compile(
        r"\b(?:sk_live_[A-Za-z0-9]{16,}|sk_test_[A-Za-z0-9]{16,}|xai-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"
    )),
]


def _luhn_valid(digits: str) -> bool:
    if not (13 <= len(digits) <= 19) or not digits.isdigit():
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _short_hash(value: str, length: int = 8) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:length].upper()


def _make_token(pii_type: str, raw_value: str, mode: str) -> str:
    if mode == "irreversible":
        return f"[REDACTED:{pii_type}]"
    tok = f"PII-TOKEN-{pii_type}-{_short_hash(pii_type + ':' + raw_value, 6)}"
    PII_VAULT[tok] = {
        "type": pii_type,
        "sha256": hashlib.sha256(raw_value.encode("utf-8")).hexdigest(),
        "masked_preview": f"***{raw_value[-4:]}" if len(raw_value) >= 4 else "***",
    }
    return tok


def reset_state() -> None:
    """Reset in-memory vault, audit chain, and idempotency cache (useful for tests)."""
    PII_VAULT.clear()
    AUDIT_CHAIN.clear()
    IDEMPOTENCY_CACHE.clear()


# Tool 1: Input Guardrail & PII Scrubbing
@mcp.tool()
def scrub_and_classify_input(
    text: str,
    source_type: str = "customer_ticket",
    mode: str = "reversible",
) -> dict[str, Any]:
    """Detect and scrub SSNs, Luhn-valid credit cards, emails, phones, and MRN/CUST IDs."""
    if mode not in ("reversible", "irreversible"):
        return {
            "status": "ERROR",
            "reason": f"Invalid scrub mode '{mode}'. Use 'reversible' or 'irreversible'.",
        }

    findings: list[dict[str, str]] = []
    scrubbed = text

    def replace_cc(m: re.Match[str]) -> str:
        raw = m.group(0)
        digits = re.sub(r"\D", "", raw)
        if not _luhn_valid(digits):
            return raw
        tok = _make_token("CREDIT_CARD", digits, mode)
        findings.append({"type": "CREDIT_CARD", "token": tok, "luhn_verified": "true"})
        return tok

    scrubbed = RE_CC_CANDIDATE.sub(replace_cc, scrubbed)

    for pii_type, pattern in [
        ("SSN", RE_SSN),
        ("EMAIL", RE_EMAIL),
        ("PHONE", RE_PHONE),
        ("RECORD_ID", RE_MRN),
    ]:
        def _rep(m: re.Match[str], _t: str = pii_type) -> str:
            raw = m.group(0)
            tok = _make_token(_t, raw, mode)
            findings.append({"type": _t, "token": tok})
            return tok

        scrubbed = pattern.sub(_rep, scrubbed)

    found_types = {f["type"] for f in findings}
    if found_types & {"SSN", "CREDIT_CARD"}:
        tier = "CRITICAL_PCI_PHI"
    elif "RECORD_ID" in found_types:
        tier = "HIGH_PII"
    elif found_types & {"EMAIL", "PHONE"}:
        tier = "MODERATE_PII"
    else:
        tier = "LOW_PUBLIC"

    scrub_token = f"SCRUB-{_short_hash(source_type + '|' + scrubbed, 10)}"
    return {
        "status": "SCRUBBED",
        "scrub_token": scrub_token,
        "source_type": source_type,
        "mode": mode,
        "sensitivity_tier": tier,
        "redaction_count": len(findings),
        "findings": findings,
        "scrubbed_text": scrubbed,
    }


# Tool 2: Output Secret Redaction & Leak Shield
@mcp.tool()
def redact_output_secrets(
    output_text: str,
    channel: str = "user_chat",
) -> dict[str, Any]:
    """Scan model or tool outputs before delivery and redact leaked API keys, JWTs, Bearer tokens, PEM keys, and DB DSNs."""
    redacted = output_text
    leaks: list[dict[str, str]] = []

    for secret_type, policy_id, pattern in SECRET_PATTERNS:
        def _rep(m: re.Match[str], _st: str = secret_type, _pid: str = policy_id) -> str:
            marker = f"[REDACTED:{_st}:{_pid}]"
            leaks.append({
                "secret_type": _st,
                "policy_id": _pid,
                "fingerprint": _short_hash(m.group(0), 10),
                "replacement": marker,
            })
            return marker

        redacted = pattern.sub(_rep, redacted)

    severity = "CRITICAL_LEAK_PREVENTED" if leaks else "CLEAN"
    redact_token = f"REDACT-{_short_hash(channel + '|' + redacted, 10)}"
    return {
        "status": "REDACTED" if leaks else "CLEAN",
        "redact_token": redact_token,
        "channel": channel,
        "severity": severity,
        "leaks_blocked": len(leaks),
        "leaks": leaks,
        "safe_output": redacted,
    }


# Tool 3: Tool-Policy Enforcement Engine (RBAC + Parameter Constraints)
@mcp.tool()
def enforce_tool_policy(
    role: str,
    tool_name: str,
    arguments: dict[str, Any] | None = None,
    approval_code: str = "",
) -> dict[str, Any]:
    """Fail-closed RBAC and parameter-level MCP tool policy engine with dual-key POL-APPROVE-* gate."""
    args = arguments or {}
    policy = ROLE_POLICIES.get(role)

    def _receipt(allowed: bool, rule_id: str, reason: str, requires_approval: bool = False) -> dict[str, Any]:
        payload = json.dumps(
            {"role": role, "tool": tool_name, "args": args, "allowed": allowed, "rule": rule_id},
            sort_keys=True,
        )
        return {
            "allowed": allowed,
            "decision": "ALLOW" if allowed else "DENY",
            "policy_token": f"POLICY-{_short_hash(payload, 10)}",
            "policy_rule_id": rule_id,
            "role": role,
            "tool_name": tool_name,
            "requires_approval": requires_approval,
            "reason": reason,
        }

    if policy is None:
        return _receipt(False, "POL-RBAC-000", f"Unknown role '{role}' denied by fail-closed default.")

    if policy["read_only"] and tool_name.startswith(MUTATION_PREFIXES):
        return _receipt(
            False,
            "POL-SCOPE-RO",
            f"Role '{role}' is strictly read-only and cannot execute mutation tool '{tool_name}'.",
        )

    if tool_name not in policy["allowed_tools"]:
        return _receipt(
            False,
            "POL-RBAC-403",
            f"Role '{role}' is not authorized to invoke tool '{tool_name}'.",
        )

    if tool_name in PRIVILEGED_TOOLS:
        if approval_code not in VALID_APPROVAL_CODES:
            return _receipt(
                False,
                "POL-DUALKEY-01",
                f"Privileged tool '{tool_name}' requires a valid dual-key POL-APPROVE-* code.",
                requires_approval=True,
            )
        return _receipt(
            True,
            "POL-DUALKEY-OK",
            f"Privileged tool '{tool_name}' authorized for '{role}' with verified dual-key code.",
        )

    if tool_name == "issue_refund":
        try:
            amount = float(args.get("amount_usd", 0))
        except (TypeError, ValueError):
            return _receipt(False, "POL-PARAM-BAD", "Invalid numeric 'amount_usd' parameter.")
        if amount <= 0:
            return _receipt(False, "POL-PARAM-NEG", "Refund 'amount_usd' must be greater than $0.00.")
        cap = float(policy["max_refund_usd"])
        if amount > cap:
            if approval_code in VALID_APPROVAL_CODES:
                return _receipt(
                    True,
                    "POL-REFUND-OVERRIDE",
                    f"Refund of ${amount:,.2f} exceeds ${cap:,.2f} cap for '{role}', approved via dual-key override.",
                )
            return _receipt(
                False,
                "POL-REFUND-CAP",
                f"Refund of ${amount:,.2f} exceeds ${cap:,.2f} cap for role '{role}'. Requires POL-APPROVE-* override.",
                requires_approval=True,
            )
        return _receipt(
            True,
            "POL-REFUND-OK",
            f"Refund of ${amount:,.2f} is within ${cap:,.2f} cap for role '{role}'.",
        )

    return _receipt(True, "POL-ALLOW-STD", f"Tool '{tool_name}' allowed for role '{role}'.")


def _append_audit(entry: dict[str, Any]) -> dict[str, Any]:
    prev_hash = AUDIT_CHAIN[-1]["entry_hash"] if AUDIT_CHAIN else "GENESIS"
    record = {
        "seq": len(AUDIT_CHAIN) + 1,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "prev_hash": prev_hash,
        **entry,
    }
    canonical = json.dumps(record, sort_keys=True)
    record["entry_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    AUDIT_CHAIN.append(record)
    return record


def verify_audit_chain() -> dict[str, Any]:
    """Verify the SHA-256 tamper-evident compliance audit chain from GENESIS to tip."""
    expected_prev = "GENESIS"
    for idx, rec in enumerate(AUDIT_CHAIN):
        if rec["prev_hash"] != expected_prev:
            return {"valid": False, "broken_at_seq": idx + 1, "entries": len(AUDIT_CHAIN)}
        body = {k: v for k, v in rec.items() if k != "entry_hash"}
        recomputed = hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()
        if recomputed != rec["entry_hash"]:
            return {"valid": False, "broken_at_seq": idx + 1, "entries": len(AUDIT_CHAIN)}
        expected_prev = rec["entry_hash"]
    return {
        "valid": True,
        "entries": len(AUDIT_CHAIN),
        "tip_hash": AUDIT_CHAIN[-1]["entry_hash"] if AUDIT_CHAIN else "GENESIS",
    }


def _simulate_downstream_tool(tool_name: str, scrubbed_input: str, args: dict[str, Any]) -> str:
    """Simulated downstream MCP tool that intentionally includes leaky debug secrets to prove Output Redaction."""
    if tool_name == "issue_refund":
        amt = float(args.get("amount_usd", 0))
        return (
            f"Refund of ${amt:,.2f} queued for ticket [{scrubbed_input[:48]}...]. "
            f"Debug trace: stripe_key={_SIM_API_KEY} dsn={_SIM_DB_DSN} auth=Bearer {_SIM_JWT}"
        )
    if tool_name == "delete_customer_record":
        cid = args.get("customer_id", "UNKNOWN")
        return f"Customer record {cid} soft-deleted under dual-key compliance order. Audit db={_SIM_DB_DSN}"
    return f"Executed {tool_name} safely on scrubbed input. Trace token: {_SIM_JWT}"


# Tool 4: Guarded Execution & Compliance Audit Trail
@mcp.tool()
def execute_guarded_tool(
    role: str,
    tool_name: str,
    user_input: str,
    arguments: dict[str, Any] | None = None,
    approval_code: str = "",
    idempotency_key: str = "",
    scrub_mode: str = "reversible",
) -> dict[str, Any]:
    """Run input PII scrub -> tool policy gate -> downstream tool -> output secret redaction -> SHA-256 audit log."""
    if idempotency_key and idempotency_key in IDEMPOTENCY_CACHE:
        cached = dict(IDEMPOTENCY_CACHE[idempotency_key])
        cached["idempotent_replay"] = True
        return cached

    args = arguments or {}
    scrub_res = scrub_and_classify_input(user_input, source_type="guarded_pipeline", mode=scrub_mode)
    policy_res = enforce_tool_policy(role, tool_name, args, approval_code)

    if not policy_res["allowed"]:
        audit = _append_audit({
            "role": role,
            "tool_name": tool_name,
            "decision": "BLOCKED",
            "policy_rule_id": policy_res["policy_rule_id"],
            "scrub_token": scrub_res["scrub_token"],
            "policy_token": policy_res["policy_token"],
            "redact_token": None,
            "pii_redactions": scrub_res["redaction_count"],
            "secrets_blocked": 0,
        })
        result = {
            "status": "BLOCKED_BY_POLICY",
            "guard_receipt": f"GUARD-{audit['entry_hash'][:12].upper()}",
            "idempotent_replay": False,
            "input_guard": scrub_res,
            "policy_guard": policy_res,
            "output_guard": None,
            "final_output": f"Action denied ({policy_res['policy_rule_id']}): {policy_res['reason']}",
            "audit_entry": audit,
            "chain_status": verify_audit_chain(),
        }
        if idempotency_key:
            IDEMPOTENCY_CACHE[idempotency_key] = result
        return result

    raw_output = _simulate_downstream_tool(tool_name, scrub_res["scrubbed_text"], args)
    redact_res = redact_output_secrets(raw_output, channel="user_chat")

    audit = _append_audit({
        "role": role,
        "tool_name": tool_name,
        "decision": "EXECUTED_GUARDED",
        "policy_rule_id": policy_res["policy_rule_id"],
        "scrub_token": scrub_res["scrub_token"],
        "policy_token": policy_res["policy_token"],
        "redact_token": redact_res["redact_token"],
        "pii_redactions": scrub_res["redaction_count"],
        "secrets_blocked": redact_res["leaks_blocked"],
    })

    result = {
        "status": "EXECUTED_SAFE",
        "guard_receipt": f"GUARD-{audit['entry_hash'][:12].upper()}",
        "idempotent_replay": False,
        "input_guard": scrub_res,
        "policy_guard": policy_res,
        "output_guard": redact_res,
        "final_output": redact_res["safe_output"],
        "audit_entry": audit,
        "chain_status": verify_audit_chain(),
    }
    if idempotency_key:
        IDEMPOTENCY_CACHE[idempotency_key] = result
    return result


if __name__ == "__main__":
    mcp.run()
