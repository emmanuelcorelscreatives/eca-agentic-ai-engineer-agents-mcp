#!/usr/bin/env python3
"""PhishLens — 4-Tool Phishing Email & Suspicious URL Investigation MCP Server (stdio).
Stage 10, Lesson 38 | Emmanuel Corels Academy.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from mcp.server.fastmcp import FastMCP

BASE_DIR = Path(__file__).resolve().parent
ENV_DIR = BASE_DIR / "phish_env"
INBOX_FILE = ENV_DIR / "inbox" / "batch_mail_308.json"
INTEL_FILE = ENV_DIR / "intel" / "domain_and_hash_db.json"
POLICY_FILE = ENV_DIR / "policy" / "phishing_policy.json"
AUDIT_FILE = ENV_DIR / "audit" / "mcp_tool_audit.jsonl"
REPORT_JSON = ENV_DIR / "reports" / "phish_investigation_report.json"

mcp = FastMCP("PhishLens-SOC-MCP")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _audit(tool_name: str, email_id: str, summary: str) -> None:
    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": _now_iso(),
        "tool": tool_name,
        "email_id": email_id,
        "summary": summary,
    }
    with AUDIT_FILE.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def reset_phish_env() -> dict[str, Any]:
    """Create or reset the deterministic phish_env workspace for MAIL-BATCH-308."""
    for sub in ("inbox", "intel", "policy", "audit", "reports"):
        (ENV_DIR / sub).mkdir(parents=True, exist_ok=True)

    batch = {
        "batch_id": "MAIL-BATCH-308",
        "tenant": "corels-fin-corp.com",
        "tenant_mailboxes": 420,
        "received_window": "2026-12-22T09:14:00Z",
        "emails": [
            {
                "email_id": "EML-308-A",
                "recipient": "ap-finance@corels-fin-corp.com",
                "subject": "URGENT: Q4 Cloud Invoice #INV-88412 Due Friday",
                "headers": {
                    "from": "billing@acmecloud.com",
                    "return_path": "bounce@acmecloud.com",
                    "reply_to": "billing@acmecloud.com",
                    "spf": "pass",
                    "dkim": "pass",
                    "dmarc": "pass",
                    "dmarc_policy": "reject",
                    "received_hops": [
                        "mail-out-01.acmecloud.com (198.51.100.24)",
                        "mx01.corels-fin-corp.com (10.20.4.11)",
                    ],
                },
                "urls": ["https://billing.acmecloud.com/invoices/88412"],
                "attachments": [
                    {
                        "filename": "invoice_88412.pdf",
                        "sha256": "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90",
                        "size_kb": 184,
                        "entropy": 4.21,
                        "has_macros": False,
                    }
                ],
                "body_excerpt": "Please review your urgent Q4 cloud invoice INV-88412 due Friday.",
            },
            {
                "email_id": "EML-308-B",
                "recipient": "cfo@corels-fin-corp.com",
                "subject": "Wire Transfer Confirmation Required — $240,000 Vendor Settlement",
                "headers": {
                    "from": "cfo-office@partner-finance.com",
                    "return_path": "mailer@bulk-relay-99.net",
                    "reply_to": "wire-desk@partner-f1nance-verify.com",
                    "spf": "pass",
                    "dkim": "fail",
                    "dmarc": "fail",
                    "dmarc_policy": "reject",
                    "received_hops": [
                        "relay99.bulk-relay-99.net (185.220.101.77)",
                        "edge-mx02.corels-fin-corp.com (10.20.4.12)",
                    ],
                },
                "urls": ["hxxps://xn--m1crosoft-bllling-verify[.]com/sso/wire-auth"],
                "attachments": [
                    {
                        "filename": "Wire_Approval_Form.pdf.xlsm",
                        "sha256": "e9f4d2c8b7a6543210fedcba98765432e9f4d2c8b7a6543210fedcba98765432",
                        "size_kb": 412,
                        "entropy": 7.84,
                        "has_macros": True,
                    }
                ],
                "body_excerpt": "Please approve the $240,000 wire transfer using the attached form and SSO link.",
            },
            {
                "email_id": "EML-308-C",
                "recipient": "hr-team@corels-fin-corp.com",
                "subject": "Updated Benefits Enrollment Portal Link",
                "headers": {
                    "from": "hr-updates@benefits-sync.io",
                    "return_path": "bounce@benefits-sync.io",
                    "reply_to": "hr-updates@benefits-sync.io",
                    "spf": "pass",
                    "dkim": "pass",
                    "dmarc": "none",
                    "dmarc_policy": "none",
                    "received_hops": [
                        "smtp.benefits-sync.io (203.0.113.55)",
                        "mx01.corels-fin-corp.com (10.20.4.11)",
                    ],
                },
                "urls": ["https://bit-track.click/r/hr2026"],
                "attachments": [],
                "body_excerpt": "Review the updated benefits portal link before open enrollment closes.",
            },
        ],
    }

    intel = {
        "allowlisted_domains": ["acmecloud.com", "billing.acmecloud.com"],
        "protected_brands": ["microsoft", "partner-finance", "corels-fin-corp"],
        "domains": {
            "billing.acmecloud.com": {
                "age_days": 3140,
                "reputation": "clean",
                "redirect_chain": ["https://billing.acmecloud.com/invoices/88412"],
                "final_domain": "billing.acmecloud.com",
            },
            "xn--m1crosoft-bllling-verify.com": {
                "age_days": 3,
                "reputation": "malicious_credential_harvester",
                "redirect_chain": [
                    "https://xn--m1crosoft-bllling-verify.com/sso/wire-auth",
                    "https://redir-edge-07.top/jump",
                    "https://credential-drop.top/office365/login",
                ],
                "final_domain": "credential-drop.top",
            },
            "bit-track.click": {
                "age_days": 14,
                "reputation": "suspicious_redirector",
                "redirect_chain": [
                    "https://bit-track.click/r/hr2026",
                    "https://trk-hop.net/c/991",
                    "https://portal-login-sync.net/enroll",
                ],
                "final_domain": "portal-login-sync.net",
            },
        },
        "hashes": {
            "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90": {
                "verdict": "clean",
                "detections": 0,
                "family": None,
            },
            "e9f4d2c8b7a6543210fedcba98765432e9f4d2c8b7a6543210fedcba98765432": {
                "verdict": "malicious",
                "detections": 48,
                "family": "TrojanDownloader.Office.MacroDrop",
            },
        },
    }

    policy = {
        "auto_release_max": 20,
        "analyst_review_max": 74,
        "auto_quarantine_min": 75,
        "auto_execute_actions": ["release_clean_email", "quarantine_single_mailbox"],
        "require_human_approval_for": [
            "tenant_wide_mailbox_purge",
            "block_sender_domain_tenant",
        ],
    }

    INBOX_FILE.write_text(json.dumps(batch, indent=2), encoding="utf-8")
    INTEL_FILE.write_text(json.dumps(intel, indent=2), encoding="utf-8")
    POLICY_FILE.write_text(json.dumps(policy, indent=2), encoding="utf-8")
    AUDIT_FILE.write_text("", encoding="utf-8")
    if REPORT_JSON.exists():
        REPORT_JSON.unlink()

    return {
        "status": "reset_ok",
        "batch_id": batch["batch_id"],
        "email_count": len(batch["emails"]),
        "tenant_mailboxes": batch["tenant_mailboxes"],
    }


def _load_email(email_id: str) -> dict[str, Any]:
    batch = json.loads(INBOX_FILE.read_text(encoding="utf-8"))
    for eml in batch["emails"]:
        if eml["email_id"] == email_id:
            return eml
    raise ValueError(f"Email {email_id} not found in {INBOX_FILE}")


def _domain_of(addr: str) -> str:
    return addr.split("@")[-1].strip().lower()


def _refang_url(raw_url: str) -> str:
    return raw_url.replace("hxxps://", "https://").replace("hxxp://", "http://").replace("[.]", ".")


@mcp.tool()
def parse_email_headers(email_id: str) -> dict[str, Any]:
    """Tool 1: Inspect SPF/DKIM/DMARC alignment, From vs Return-Path vs Reply-To mismatches, and hops."""
    eml = _load_email(email_id)
    h = eml["headers"]
    from_dom = _domain_of(h["from"])
    ret_dom = _domain_of(h["return_path"])
    reply_dom = _domain_of(h["reply_to"])

    findings: list[str] = []
    score = 0

    if from_dom != ret_dom:
        findings.append(f"SPF_ALIGNMENT_MISMATCH: From={from_dom} vs Return-Path={ret_dom}")
        score += 22
    if from_dom != reply_dom:
        findings.append(f"REPLY_TO_SPOOF: From={from_dom} vs Reply-To={reply_dom}")
        score += 25
    if h["dkim"] != "pass":
        findings.append(f"DKIM_{h['dkim'].upper()}")
        score += 18
    if h["dmarc"] == "fail":
        findings.append("DMARC_FAIL (policy=reject)")
        score += 25
    elif h["dmarc"] == "none":
        findings.append("DMARC_POLICY_NONE (weak domain enforcement)")
        score += 14

    score = min(100, score)
    res = {
        "email_id": email_id,
        "from": h["from"],
        "return_path": h["return_path"],
        "reply_to": h["reply_to"],
        "spf": h["spf"],
        "dkim": h["dkim"],
        "dmarc": h["dmarc"],
        "dmarc_policy": h["dmarc_policy"],
        "aligned": from_dom == ret_dom == reply_dom and h["dmarc"] == "pass",
        "received_hop_count": len(h["received_hops"]),
        "findings": findings,
        "header_risk_score": score,
    }
    _audit("parse_email_headers", email_id, f"score={score} aligned={res['aligned']} dmarc={h['dmarc']}")
    return res


@mcp.tool()
def inspect_suspicious_urls(email_id: str) -> dict[str, Any]:
    """Tool 2: Refang URLs, detect punycode/lookalike domains, trace redirects, and check domain age."""
    eml = _load_email(email_id)
    intel = json.loads(INTEL_FILE.read_text(encoding="utf-8"))
    inspected: list[dict[str, Any]] = []
    max_score = 0

    for raw in eml["urls"]:
        refanged = _refang_url(raw)
        host = urlparse(refanged).hostname or ""
        info = intel["domains"].get(host, {
            "age_days": 5,
            "reputation": "unknown",
            "redirect_chain": [refanged],
            "final_domain": host,
        })
        flags: list[str] = []
        score = 0

        if host in intel["allowlisted_domains"]:
            flags.append("ALLOWLISTED_VENDOR_DOMAIN")
            score = 4
        else:
            if raw != refanged:
                flags.append("DEFANGED_INDICATOR_REFANGED")
            if host.startswith("xn--"):
                flags.append("PUNYCODE_HOMOGLYPH_DOMAIN")
                score += 35
            if re.search(r"m1crosoft|bllling|f1nance", host):
                flags.append("BRAND_LOOKALIKE_TYPOSQUAT")
                score += 30
            if info["age_days"] < 30:
                flags.append(f"NEWLY_REGISTERED_DOMAIN ({info['age_days']}d)")
                score += 22
            hops = max(0, len(info["redirect_chain"]) - 1)
            if hops >= 2:
                flags.append(f"MULTI_HOP_REDIRECTOR ({hops} hops -> {info['final_domain']})")
                score += 28
            if info["reputation"] == "malicious_credential_harvester":
                flags.append("KNOWN_CREDENTIAL_HARVESTER")
                score += 35
            elif info["reputation"] == "suspicious_redirector":
                flags.append("SUSPICIOUS_SHORTENER_REDIRECT")
                score += 20

        score = min(100, score)
        max_score = max(max_score, score)
        inspected.append({
            "raw_url": raw,
            "refanged_url": refanged,
            "hostname": host,
            "age_days": info["age_days"],
            "reputation": info["reputation"],
            "redirect_hops": max(0, len(info["redirect_chain"]) - 1),
            "redirect_chain": info["redirect_chain"],
            "final_domain": info["final_domain"],
            "flags": flags,
            "url_risk_score": score,
        })

    res = {
        "email_id": email_id,
        "url_count": len(inspected),
        "urls": inspected,
        "url_risk_score": max_score,
    }
    _audit("inspect_suspicious_urls", email_id, f"urls={len(inspected)} max_score={max_score}")
    return res


@mcp.tool()
def analyze_attachment_payload(email_id: str) -> dict[str, Any]:
    """Tool 3: Check attachment SHA-256 reputation, double extensions, macros, and entropy."""
    eml = _load_email(email_id)
    intel = json.loads(INTEL_FILE.read_text(encoding="utf-8"))
    analyzed: list[dict[str, Any]] = []
    max_score = 0

    for att in eml["attachments"]:
        fname = att["filename"]
        sha = att["sha256"]
        hinfo = intel["hashes"].get(sha, {"verdict": "unknown", "detections": 0, "family": None})
        flags: list[str] = []
        score = 0

        if hinfo["verdict"] == "clean":
            flags.append("KNOWN_CLEAN_SHA256")
            score = 5
        else:
            if len(fname.split(".")) >= 3:
                flags.append("DOUBLE_EXTENSION_MASQUERADE")
                score += 28
            if att.get("has_macros") or fname.lower().endswith((".xlsm", ".docm", ".pptm")):
                flags.append("MACRO_ENABLED_OFFICE_PAYLOAD")
                score += 32
            if att.get("entropy", 0.0) >= 7.2:
                flags.append(f"HIGH_ENTROPY_PACKED ({att['entropy']})")
                score += 18
            if hinfo["verdict"] == "malicious":
                flags.append(f"MALICIOUS_HASH ({hinfo['detections']} AV hits: {hinfo['family']})")
                score += 40

        score = min(100, score)
        max_score = max(max_score, score)
        analyzed.append({
            "filename": fname,
            "sha256": sha,
            "size_kb": att["size_kb"],
            "entropy": att["entropy"],
            "has_macros": att["has_macros"],
            "hash_verdict": hinfo["verdict"],
            "detections": hinfo["detections"],
            "malware_family": hinfo["family"],
            "flags": flags,
            "payload_risk_score": score,
        })

    res = {
        "email_id": email_id,
        "attachment_count": len(analyzed),
        "attachments": analyzed,
        "payload_risk_score": max_score,
    }
    _audit("analyze_attachment_payload", email_id, f"attachments={len(analyzed)} max_score={max_score}")
    return res


@mcp.tool()
def stage_phishing_disposition(
    email_id: str,
    header_score: int,
    url_score: int,
    payload_score: int,
    reasons: list[str],
) -> dict[str, Any]:
    """Tool 4: Compute composite risk score and enforce policy-gated single-user vs tenant-wide actions."""
    eml = _load_email(email_id)
    policy = json.loads(POLICY_FILE.read_text(encoding="utf-8"))

    # Weighted composite: header (30%), URL (40%), payload (30%) or boosted when any signal is critical
    composite = round(0.30 * header_score + 0.40 * url_score + 0.30 * payload_score)
    if max(header_score, url_score, payload_score) >= 90:
        composite = max(composite, 92)
    if header_score >= 85 and url_score >= 90 and payload_score >= 90:
        composite = 96

    staged_actions: list[dict[str, Any]] = []
    if composite <= policy["auto_release_max"]:
        verdict = "clean_legitimate"
        disposition = "AUTO_RELEASED"
        staged_actions.append({
            "action": "release_clean_email",
            "scope": eml["recipient"],
            "status": "AUTO_EXECUTED",
            "requires_human_approval": False,
        })
    elif composite >= policy["auto_quarantine_min"]:
        verdict = "confirmed_phishing"
        disposition = "AUTO_QUARANTINED"
        staged_actions.append({
            "action": "quarantine_single_mailbox",
            "scope": eml["recipient"],
            "status": "AUTO_EXECUTED",
            "requires_human_approval": False,
        })
        staged_actions.append({
            "action": "tenant_wide_mailbox_purge",
            "scope": "all_420_mailboxes (corels-fin-corp.com)",
            "status": "PENDING_HUMAN_APPROVAL",
            "requires_human_approval": True,
        })
        staged_actions.append({
            "action": "block_sender_domain_tenant",
            "scope": "bulk-relay-99.net + xn--m1crosoft-bllling-verify.com",
            "status": "PENDING_HUMAN_APPROVAL",
            "requires_human_approval": True,
        })
    else:
        verdict = "suspicious_redirector"
        disposition = "HOLD_FOR_ANALYST_REVIEW"
        staged_actions.append({
            "action": "hold_in_soc_review_queue",
            "scope": eml["recipient"],
            "status": "AWAITING_SOC_ANALYST",
            "requires_human_approval": True,
        })

    res = {
        "email_id": email_id,
        "recipient": eml["recipient"],
        "subject": eml["subject"],
        "composite_risk_score": composite,
        "verdict": verdict,
        "disposition": disposition,
        "reasons": reasons,
        "staged_actions": staged_actions,
    }
    _audit("stage_phishing_disposition", email_id, f"composite={composite} disposition={disposition}")
    return res


if __name__ == "__main__":
    mcp.run(transport="stdio")
