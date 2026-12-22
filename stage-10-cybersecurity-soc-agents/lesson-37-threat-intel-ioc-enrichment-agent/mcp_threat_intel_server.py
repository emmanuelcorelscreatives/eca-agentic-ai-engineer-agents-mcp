#!/usr/bin/env python3
"""ThreatPulse 4-Tool Threat-Intelligence & IOC Enrichment MCP Server (stdio).

Tools:
  1. normalize_and_extract_iocs  - Refang obfuscated indicators ([.], hxxp) & classify type
  2. enrich_ioc_multifeed        - Correlate VT/AbuseIPDB/OTX/STIX + CDN allowlist scoring
  3. correlate_threat_campaign   - Link IOCs into shared attack campaigns & MITRE ATT&CK
  4. stage_soc_response          - Apply policy actions with human-approval firewall gate
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

BASE_DIR = Path(__file__).resolve().parent
SOC_ENV = BASE_DIR / "soc_env"
FEEDS_DIR = SOC_ENV / "feeds"
ALERTS_DIR = SOC_ENV / "alerts"
POLICY_DIR = SOC_ENV / "policy"
REPORTS_DIR = SOC_ENV / "reports"

mcp = FastMCP("ThreatPulse-SOC-MCP")


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _append_audit(tool_name: str, summary: str, details: dict[str, Any]) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": _utc_now(),
        "tool": tool_name,
        "summary": summary,
        "details": details,
    }
    with (REPORTS_DIR / "audit_trail.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def reset_soc_env() -> dict[str, Any]:
    """Create or reset the deterministic SOC threat-intel & alert workspace."""
    for d in (FEEDS_DIR, ALERTS_DIR, POLICY_DIR, REPORTS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    for old in REPORTS_DIR.glob("*"):
        if old.is_file():
            old.unlink()

    threat_intel_db = {
        "allowlisted_cdns": {
            "151.101.1.69": {
                "provider": "Fastly Global CDN",
                "asn": "AS54113",
                "reason": "Verified corporate documentation and software update CDN",
            },
            "104.18.26.120": {
                "provider": "Cloudflare Edge CDN",
                "asn": "AS13335",
                "reason": "Verified SaaS proxy edge",
            },
        },
        "indicators": {
            "151.101.1.69": {
                "type": "ip",
                "vt_detections": 1,
                "vt_total": 72,
                "abuseipdb_confidence": 8,
                "otx_pulses": 1,
                "stale_single_feed_hit": True,
                "malware_family": None,
                "campaign_id": None,
                "mitre_attack": [],
                "notes": "Single stale community blocklist entry from 190 days ago; verified Fastly CDN.",
            },
            "login-microsoft-sec.support": {
                "type": "domain",
                "vt_detections": 29,
                "vt_total": 72,
                "abuseipdb_confidence": 0,
                "otx_pulses": 14,
                "domain_age_days": 4,
                "malware_family": "ShadowDrop Phishing Kit",
                "campaign_id": "CMP-2026-SHADOWDROP",
                "mitre_attack": ["T1566.002", "T1071.001"],
                "notes": "Freshly registered credential-harvesting and stage-1 loader domain.",
            },
            "185.220.101.44": {
                "type": "ip",
                "vt_detections": 48,
                "vt_total": 72,
                "abuseipdb_confidence": 96,
                "otx_pulses": 31,
                "malware_family": "LummaC2 Beacon",
                "campaign_id": "CMP-2026-SHADOWDROP",
                "mitre_attack": ["T1071.001", "T1041"],
                "notes": "Active HTTPS C2 server receiving exfiltrated session tokens.",
            },
            "9b74c9897bac770ffc029102a200c5de": {
                "type": "hash",
                "vt_detections": 54,
                "vt_total": 72,
                "abuseipdb_confidence": 0,
                "otx_pulses": 22,
                "malware_family": "ShadowDrop Loader",
                "campaign_id": "CMP-2026-SHADOWDROP",
                "mitre_attack": ["T1059.001", "T1105"],
                "c2_callback_ip": "185.220.101.44",
                "notes": "PowerShell-invoking dropper svchost_updater.exe observed beaconing to 185.220.101.44.",
            },
        },
    }

    incoming_batch = {
        "batch_id": "BATCH-407",
        "received_at": "2026-12-22T02:15:00Z",
        "source_siem": "SentinelEdge-SOC-01",
        "affected_host": "FIN-WS-019",
        "raw_alerts": [
            {
                "alert_id": "ALRT-7701",
                "raw_indicator": "151.101.1.69",
                "context": "Outbound TLS 443 from FIN-WS-019 to docs CDN",
            },
            {
                "alert_id": "ALRT-7702",
                "raw_indicator": "hxxps://login-microsoft-sec[.]support/auth",
                "context": "Email gateway click log from payroll user",
            },
            {
                "alert_id": "ALRT-7703",
                "raw_indicator": "185.220.101.44",
                "context": "Repeated 60-second HTTPS beacons from FIN-WS-019",
            },
            {
                "alert_id": "ALRT-7704",
                "raw_indicator": "9b74c9897bac770ffc029102a200c5de",
                "context": "EDR process creation hash for svchost_updater.exe",
            },
        ],
    }

    triage_policy = {
        "version": "2.1",
        "thresholds": {
            "suppress_max": 29,
            "monitor_max": 69,
            "critical_min": 70,
        },
        "allowlisted_cdn_max_score": 10,
        "firewall_block_requires_human_approval": True,
        "auto_edr_quarantine_on_critical": True,
    }

    (FEEDS_DIR / "threat_intel_db.json").write_text(json.dumps(threat_intel_db, indent=2), encoding="utf-8")
    (ALERTS_DIR / "incoming_batch.json").write_text(json.dumps(incoming_batch, indent=2), encoding="utf-8")
    (POLICY_DIR / "triage_policy.json").write_text(json.dumps(triage_policy, indent=2), encoding="utf-8")

    return {
        "status": "reset_complete",
        "batch_id": "BATCH-407",
        "raw_alert_count": len(incoming_batch["raw_alerts"]),
        "workspace": str(SOC_ENV),
    }


def refang_indicator(raw: str) -> str:
    """Normalize defanged SOC indicators (hxxp, [.], whitespace, URL paths)."""
    cleaned = raw.strip()
    cleaned = re.sub(r"^hxxps?://", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"^https?://", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.replace("[.]", ".").replace("(.)", ".")
    cleaned = cleaned.split("/")[0].lower()
    return cleaned


def classify_indicator(indicator: str) -> str:
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", indicator):
        return "ip"
    if re.fullmatch(r"[a-f0-9]{32}|[a-f0-9]{64}", indicator):
        return "hash"
    if "." in indicator and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", indicator):
        return "domain"
    return "unknown"


@mcp.tool()
def normalize_and_extract_iocs(batch_id: str = "BATCH-407") -> dict[str, Any]:
    """Refang, normalize, deduplicate, and classify raw SIEM alert indicators."""
    batch = json.loads((ALERTS_DIR / "incoming_batch.json").read_text(encoding="utf-8"))
    if batch["batch_id"] != batch_id:
        raise ValueError(f"Unknown batch_id: {batch_id}")

    normalized = []
    seen = set()
    for alert in batch["raw_alerts"]:
        ind = refang_indicator(alert["raw_indicator"])
        if ind in seen:
            continue
        seen.add(ind)
        ioc_type = classify_indicator(ind)
        normalized.append({
            "alert_id": alert["alert_id"],
            "raw_indicator": alert["raw_indicator"],
            "indicator": ind,
            "ioc_type": ioc_type,
            "was_defanged": ind != alert["raw_indicator"].strip().lower(),
            "context": alert["context"],
        })

    result = {
        "batch_id": batch_id,
        "affected_host": batch["affected_host"],
        "count": len(normalized),
        "iocs": normalized,
    }
    _append_audit("normalize_and_extract_iocs", f"Normalized {len(normalized)} IOCs from {batch_id}", {"count": len(normalized)})
    return result


@mcp.tool()
def enrich_ioc_multifeed(indicator: str, ioc_type: str) -> dict[str, Any]:
    """Enrich one IOC across VT, AbuseIPDB, OTX, and corporate CDN allowlists."""
    db = json.loads((FEEDS_DIR / "threat_intel_db.json").read_text(encoding="utf-8"))
    policy = json.loads((POLICY_DIR / "triage_policy.json").read_text(encoding="utf-8"))

    clean_ind = refang_indicator(indicator)
    cdn_info = db["allowlisted_cdns"].get(clean_ind)
    rec = db["indicators"].get(clean_ind)

    if not rec:
        out = {
            "indicator": clean_ind,
            "ioc_type": ioc_type,
            "risk_score": 0,
            "verdict": "SUPPRESS_FALSE_POSITIVE",
            "allowlisted": False,
            "campaign_id": None,
            "mitre_attack": [],
            "notes": "No threat-intel hits across feeds.",
        }
        _append_audit("enrich_ioc_multifeed", f"No hits for {clean_ind}", out)
        return out

    vt_ratio = (rec["vt_detections"] / max(rec["vt_total"], 1)) * 100
    otx_component = min(rec["otx_pulses"] * 2.5, 35)
    abuse_component = rec.get("abuseipdb_confidence", 0) * 0.45
    age_bonus = 20 if rec.get("domain_age_days", 999) <= 14 else 0
    raw_score = int(round(min(100, vt_ratio * 0.65 + otx_component + abuse_component + age_bonus)))

    if cdn_info:
        score = min(raw_score, policy["allowlisted_cdn_max_score"])
        verdict = "SUPPRESS_FALSE_POSITIVE"
    elif raw_score >= policy["thresholds"]["critical_min"]:
        score = raw_score
        verdict = "CRITICAL_CONTAIN_AND_ESCALATE"
    elif raw_score > policy["thresholds"]["suppress_max"]:
        score = raw_score
        verdict = "MONITOR_ANALYST_REVIEW"
    else:
        score = raw_score
        verdict = "SUPPRESS_FALSE_POSITIVE"

    out = {
        "indicator": clean_ind,
        "ioc_type": rec["type"],
        "vt_detections": f"{rec['vt_detections']}/{rec['vt_total']}",
        "abuseipdb_confidence": rec.get("abuseipdb_confidence", 0),
        "otx_pulses": rec["otx_pulses"],
        "allowlisted": bool(cdn_info),
        "cdn_provider": cdn_info["provider"] if cdn_info else None,
        "risk_score": score,
        "verdict": verdict,
        "malware_family": rec.get("malware_family"),
        "campaign_id": rec.get("campaign_id"),
        "mitre_attack": rec.get("mitre_attack", []),
        "notes": rec["notes"],
    }
    _append_audit("enrich_ioc_multifeed", f"Enriched {clean_ind} -> {verdict} ({score}/100)", {"indicator": clean_ind, "score": score, "verdict": verdict})
    return out


@mcp.tool()
def correlate_threat_campaign(enriched_indicators_json: str) -> dict[str, Any]:
    """Correlate enriched IOCs into shared attack campaigns and MITRE ATT&CK techniques."""
    items = json.loads(enriched_indicators_json)
    campaigns: dict[str, dict[str, Any]] = {}
    suppressed = []
    critical = []

    for item in items:
        if item["verdict"] == "SUPPRESS_FALSE_POSITIVE":
            suppressed.append(item["indicator"])
        elif item["verdict"] == "CRITICAL_CONTAIN_AND_ESCALATE":
            critical.append(item["indicator"])

        cid = item.get("campaign_id")
        if cid:
            grp = campaigns.setdefault(cid, {
                "campaign_id": cid,
                "indicators": [],
                "malware_families": [],
                "mitre_attack": [],
                "max_risk_score": 0,
            })
            grp["indicators"].append(item["indicator"])
            if item.get("malware_family") and item["malware_family"] not in grp["malware_families"]:
                grp["malware_families"].append(item["malware_family"])
            for tech in item.get("mitre_attack", []):
                if tech not in grp["mitre_attack"]:
                    grp["mitre_attack"].append(tech)
            grp["max_risk_score"] = max(grp["max_risk_score"], item["risk_score"])

    result = {
        "total_indicators": len(items),
        "critical_count": len(critical),
        "suppressed_false_positives": suppressed,
        "critical_indicators": critical,
        "campaigns": list(campaigns.values()),
    }
    _append_audit("correlate_threat_campaign", f"Correlated {len(campaigns)} campaign(s), {len(critical)} critical, {len(suppressed)} suppressed", result)
    return result


@mcp.tool()
def stage_soc_response(batch_id: str, enriched_indicators_json: str, campaign_summary_json: str) -> dict[str, Any]:
    """Stage policy-compliant containment actions and publish JSON + Markdown SOC reports."""
    policy = json.loads((POLICY_DIR / "triage_policy.json").read_text(encoding="utf-8"))
    batch = json.loads((ALERTS_DIR / "incoming_batch.json").read_text(encoding="utf-8"))
    enriched = json.loads(enriched_indicators_json)
    correlation = json.loads(campaign_summary_json)

    actions = []
    for item in enriched:
        ind = item["indicator"]
        if item["verdict"] == "SUPPRESS_FALSE_POSITIVE":
            actions.append({
                "indicator": ind,
                "action": "SUPPRESS_ALERT",
                "status": "AUTO_EXECUTED",
                "reason": f"Allowlisted CDN ({item.get('cdn_provider')})" if item["allowlisted"] else "Low risk score",
            })
        elif item["verdict"] == "CRITICAL_CONTAIN_AND_ESCALATE":
            if item["ioc_type"] == "hash":
                actions.append({
                    "indicator": ind,
                    "action": "EDR_QUARANTINE_HOST",
                    "target": batch["affected_host"],
                    "status": "AUTO_EXECUTED" if policy["auto_edr_quarantine_on_critical"] else "PENDING_HUMAN_APPROVAL",
                    "reason": f"Confirmed malware dropper ({item.get('malware_family')})",
                })
            else:
                fw_status = "PENDING_HUMAN_APPROVAL" if policy["firewall_block_requires_human_approval"] else "AUTO_EXECUTED"
                actions.append({
                    "indicator": ind,
                    "action": "EDGE_FIREWALL_BLOCK",
                    "target": ind,
                    "status": fw_status,
                    "reason": "Requires human-in-the-loop sign-off to prevent accidental self-DoS",
                })

    report = {
        "batch_id": batch_id,
        "generated_at": _utc_now(),
        "affected_host": batch["affected_host"],
        "metrics": {
            "total_iocs": correlation["total_indicators"],
            "critical_escalated": correlation["critical_count"],
            "false_positives_suppressed": len(correlation["suppressed_false_positives"]),
            "campaigns_detected": len(correlation["campaigns"]),
            "firewall_blocks_pending_approval": sum(1 for a in actions if a["status"] == "PENDING_HUMAN_APPROVAL"),
        },
        "enriched_indicators": enriched,
        "campaigns": correlation["campaigns"],
        "response_actions": actions,
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORTS_DIR / f"triage_{batch_id}_report.json"
    md_path = REPORTS_DIR / f"triage_{batch_id}_report.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    md_lines = [
        f"# ThreatPulse SOC Triage Report — {batch_id}",
        f"- **Affected Host:** {batch['affected_host']}",
        f"- **Total IOCs Triaged:** {report['metrics']['total_iocs']}",
        f"- **Critical Escalated:** {report['metrics']['critical_escalated']}",
        f"- **False Positives Suppressed:** {report['metrics']['false_positives_suppressed']}",
        f"- **Firewall Blocks Pending Human Approval:** {report['metrics']['firewall_blocks_pending_approval']}",
        "",
        "## Correlated Campaigns",
    ]
    for c in correlation["campaigns"]:
        md_lines.append(
            f"- **{c['campaign_id']}**: {', '.join(c['indicators'])} | MITRE ATT&CK: {', '.join(c['mitre_attack'])}"
        )
    md_lines.append("")
    md_lines.append("## Staged Response Actions")
    for a in actions:
        md_lines.append(f"- {a['indicator']} -> **{a['action']}** ({a['status']}) — {a['reason']}")
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    _append_audit("stage_soc_response", f"Published report for {batch_id} with {len(actions)} actions", report["metrics"])
    return {
        "batch_id": batch_id,
        "json_report": str(json_path),
        "markdown_report": str(md_path),
        "metrics": report["metrics"],
        "response_actions": actions,
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
