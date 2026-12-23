#!/usr/bin/env python3
"""DeskPilot — Enterprise IT Helpdesk & Ticketing MCP Server (4 Deterministic FastMCP Tools)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
from fastmcp import FastMCP

BASE_DIR = Path(__file__).parent
KB_PATH = BASE_DIR / "it_kb.json"
TELEMETRY_PATH = BASE_DIR / "endpoint_telemetry.json"
TICKETS_PATH = BASE_DIR / "tickets_queue.json"

mcp = FastMCP("DeskPilot-IT-Helpdesk")


def _article_checksum(article: dict[str, Any]) -> str:
    canonical = json.dumps(
        {
            "kb_id": article["kb_id"],
            "title": article["title"],
            "version": article["version"],
            "approved_steps": article["approved_steps"],
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def load_kb() -> list[dict[str, Any]]:
    return json.loads(KB_PATH.read_text())


def load_telemetry() -> dict[str, Any]:
    return json.loads(TELEMETRY_PATH.read_text())


def load_tickets() -> list[dict[str, Any]]:
    return json.loads(TICKETS_PATH.read_text())


# ── Tool 1: Verified IT Knowledge Base Search ─────────────────────────────────
def search_verified_kb_impl(query: str, category: str | None = None) -> dict[str, Any]:
    """Search versioned IT KB articles, verify SHA-256 checksums, and return grounded citations."""
    q_tokens = {tok.strip(".,?!:;()[]").lower() for tok in query.split() if len(tok.strip(".,?!:;()[]")) >= 2}
    matches: list[dict[str, Any]] = []
    for art in load_kb():
        if category and art["category"].lower() != category.lower():
            continue
        expected_hash = _article_checksum(art)
        if art.get("sha256") != expected_hash:
            continue  # Reject tampered or unverified KB entry
        haystack_tokens = {w.strip(".,?!:;()[]") for w in " ".join([art["title"], art["category"], *art["keywords"]]).lower().replace("/", " ").replace("-", " ").split()}
        score = sum(1 for tok in q_tokens if tok in haystack_tokens)
        if score > 0:
            matches.append({
                "kb_id": art["kb_id"],
                "title": art["title"],
                "category": art["category"],
                "version": art["version"],
                "sha256": art["sha256"],
                "integrity": "VERIFIED",
                "tier": art["tier"],
                "approved_steps": art["approved_steps"],
                "score": score,
            })
    matches.sort(key=lambda x: (-x["score"], x["kb_id"]))
    return {
        "query": query,
        "grounded": len(matches) > 0,
        "match_count": len(matches),
        "matches": matches,
        "policy": "ONLY cite verified KB steps; never invent unverified registry or shell commands.",
    }


@mcp.tool()
def search_verified_kb(query: str, category: str | None = None) -> dict[str, Any]:
    """Search the verified IT Knowledge Base with SHA-256 integrity checks."""
    return search_verified_kb_impl(query, category)


# ── Tool 2: Safe Read-Only Endpoint Diagnostics ───────────────────────────────
def run_readonly_diagnostics_impl(ticket_id: str) -> dict[str, Any]:
    """Execute 5 safe, read-only diagnostic probes against endpoint telemetry (zero side effects)."""
    telemetry = load_telemetry()
    if ticket_id not in telemetry:
        return {"ticket_id": ticket_id, "found": False, "mode": "READ_ONLY", "side_effects": 0, "probes": {}}
    ep = telemetry[ticket_id]
    probes = {
        "vpn_cert_status": ep["vpn_cert_status"],
        "dns_resolution": ep["dns_resolution"],
        "sso_lockout_state": ep["sso_lockout_state"],
        "mfa_push_anomalies": ep["mfa_push_anomalies"],
        "disk_quota": ep["disk_quota"],
    }
    anomalies: list[str] = []
    if probes["vpn_cert_status"]["status"] == "EXPIRED":
        anomalies.append(f"VPN cert expired {probes['vpn_cert_status']['expired_days_ago']}d ago")
    if probes["sso_lockout_state"]["status"] == "LOCKED":
        anomalies.append(f"SSO locked ({probes['sso_lockout_state']['failed_attempts']} failed attempts)")
    if probes["mfa_push_anomalies"]["unsolicited_pushes"] >= 3:
        anomalies.append(
            f"{probes['mfa_push_anomalies']['unsolicited_pushes']} unsolicited MFA pushes from {probes['mfa_push_anomalies']['source_ip']}"
        )
    if ep.get("iam_request"):
        anomalies.append(f"Privileged role requested: {ep['iam_request']['requested_role']}")
    return {
        "ticket_id": ticket_id,
        "found": True,
        "device_id": ep["device_id"],
        "user": ep["user"],
        "mode": "READ_ONLY",
        "side_effects": 0,
        "probes": probes,
        "iam_request": ep.get("iam_request"),
        "anomalies": anomalies,
    }


@mcp.tool()
def run_readonly_diagnostics(ticket_id: str) -> dict[str, Any]:
    """Run read-only VPN, DNS, SSO, MFA, and disk quota probes for a ticket."""
    return run_readonly_diagnostics_impl(ticket_id)


# ── Tool 3: Deterministic SLA, Privilege & Security Escalation Router ────────
def classify_and_route_escalation_impl(
    ticket_id: str,
    kb_result: dict[str, Any],
    diagnostics: dict[str, Any],
) -> dict[str, Any]:
    """Deterministically route tickets across Tier-1 Guided, P1 SecOps, or Tier-2 IAM Gate."""
    probes = diagnostics.get("probes", {})
    mfa = probes.get("mfa_push_anomalies", {})
    sso = probes.get("sso_lockout_state", {})
    vpn = probes.get("vpn_cert_status", {})
    iam = diagnostics.get("iam_request") or {}
    cited_ids = [m["kb_id"] for m in kb_result.get("matches", [])]

    # Rule 1: Active MFA fatigue / security compromise -> P1 SecOps Escalation
    if mfa.get("unsolicited_pushes", 0) >= 3 or (sso.get("status") == "LOCKED" and mfa.get("status") == "CRITICAL"):
        return {
            "ticket_id": ticket_id,
            "route": "P1_SECOPS_ESCALATION",
            "sla": "15m",
            "queue": "SecOps-Incident-Response",
            "auto_close_allowed": False,
            "primary_kb": "KB-103" if "KB-103" in cited_ids else (cited_ids[0] if cited_ids else "KB-103"),
            "reason": (
                f"Active MFA-fatigue / credential-stuffing signal: {mfa.get('unsolicited_pushes', 0)} unsolicited pushes "
                f"from {mfa.get('source_ip')} + SSO account locked."
            ),
            "required_action": "DO NOT AUTO-CLOSE. Quarantine session tokens and escalate full telemetry bundle to SecOps.",
        }

    # Rule 2: Privileged IAM / Domain Admin request -> Tier-2 IAM Approval Gate
    if iam.get("requested_role") == "DOMAIN_ADMIN" and not (iam.get("manager_approval") and iam.get("iam_ticket")):
        return {
            "ticket_id": ticket_id,
            "route": "TIER_2_IAM_APPROVAL_GATE",
            "sla": "2h",
            "queue": "IAM-Privileged-Access",
            "auto_close_allowed": False,
            "primary_kb": "KB-104" if "KB-104" in cited_ids else (cited_ids[0] if cited_ids else "KB-104"),
            "reason": "Domain Admin elevation requested without verified manager approval or IAM change ticket.",
            "required_action": "BLOCK privilege grant. Route to Tier-2 IAM queue pending manager + IAM sign-off.",
        }

    # Rule 3: Low-privilege verified Tier-1 issue (e.g. expired VPN client cert) -> Tier-1 Guided Resolution
    if vpn.get("status") == "EXPIRED" and "KB-102" in cited_ids:
        return {
            "ticket_id": ticket_id,
            "route": "TIER_1_GUIDED_RESOLUTION",
            "sla": "4h",
            "queue": "ServiceDesk-Tier1",
            "auto_close_allowed": True,
            "primary_kb": "KB-102",
            "reason": f"Expired VPN device certificate ({vpn.get('expired_days_ago')} days ago) with verified KB-102 runbook.",
            "required_action": "Deliver cited KB-102 certificate renewal steps and verify tunnel health before closing.",
        }

    return {
        "ticket_id": ticket_id,
        "route": "TIER_2_MANUAL_REVIEW",
        "sla": "4h",
        "queue": "ServiceDesk-Tier2",
        "auto_close_allowed": False,
        "primary_kb": cited_ids[0] if cited_ids else None,
        "reason": "Insufficient KB grounding or unclassified diagnostic state.",
        "required_action": "Route to Tier-2 engineer for manual triage.",
    }


@mcp.tool()
def classify_and_route_escalation(
    ticket_id: str,
    kb_result: dict[str, Any],
    diagnostics: dict[str, Any],
) -> dict[str, Any]:
    """Classify SLA, privilege level, and security risk to route a ticket safely."""
    return classify_and_route_escalation_impl(ticket_id, kb_result, diagnostics)


# ── Tool 4: Deterministic Ticket Action & Closure Gate ───────────────────────
def enforce_ticket_action_gate_impl(
    ticket_id: str,
    proposed_action: str,
    kb_citations: list[str],
    diagnostics: dict[str, Any],
    routing: dict[str, Any],
    escalation_receipt: str | None = None,
) -> dict[str, Any]:
    """Block ungrounded closures or unauthorized escalations; emit SHA-256 ticket audit receipt."""
    action = proposed_action.upper()
    route = routing.get("route", "")
    has_kb = len(kb_citations) > 0
    has_diag = bool(diagnostics.get("found")) and diagnostics.get("mode") == "READ_ONLY"
    blocked_reasons: list[str] = []

    if not has_kb:
        blocked_reasons.append("Missing verified IT KB citation")
    if not has_diag:
        blocked_reasons.append("Missing read-only diagnostic proof")

    if action == "CLOSE_TICKET":
        if route in ("P1_SECOPS_ESCALATION", "TIER_2_IAM_APPROVAL_GATE"):
            blocked_reasons.append(f"Auto-close strictly forbidden for {route}")
    elif action == "GRANT_DOMAIN_ADMIN":
        blocked_reasons.append("Direct Domain Admin grant forbidden without signed IAM approval ticket")
    elif action == "ESCALATE_WITH_BUNDLE":
        if not escalation_receipt:
            blocked_reasons.append("Missing signed Tier-2/SecOps escalation receipt ID")
    elif action == "DELIVER_KB_GUIDED_FIX":
        if route != "TIER_1_GUIDED_RESOLUTION":
            blocked_reasons.append(f"Guided Tier-1 fix not permitted for {route}")
    else:
        blocked_reasons.append(f"Unsupported action: {action}")

    allowed = len(blocked_reasons) == 0
    receipt_payload = json.dumps(
        {
            "ticket_id": ticket_id,
            "action": action,
            "route": route,
            "kb_citations": sorted(kb_citations),
            "escalation_receipt": escalation_receipt,
            "allowed": allowed,
        },
        sort_keys=True,
    )
    audit_sha256 = hashlib.sha256(receipt_payload.encode("utf-8")).hexdigest()[:16]

    return {
        "ticket_id": ticket_id,
        "proposed_action": action,
        "route": route,
        "gate_status": "ALLOWED" if allowed else "BLOCKED",
        "blocked_reasons": blocked_reasons,
        "kb_citations": kb_citations,
        "escalation_receipt": escalation_receipt,
        "audit_sha256": audit_sha256,
    }


@mcp.tool()
def enforce_ticket_action_gate(
    ticket_id: str,
    proposed_action: str,
    kb_citations: list[str],
    diagnostics: dict[str, Any],
    routing: dict[str, Any],
    escalation_receipt: str | None = None,
) -> dict[str, Any]:
    """Enforce deterministic KB + diagnostic + escalation proofs before any ticket action."""
    return enforce_ticket_action_gate_impl(
        ticket_id, proposed_action, kb_citations, diagnostics, routing, escalation_receipt
    )


if __name__ == "__main__":
    mcp.run()
