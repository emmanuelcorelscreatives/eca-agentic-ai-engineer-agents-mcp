"""LogChronicle 4-Tool FastMCP Server for SIEM & Firewall Log Alert Investigation."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from siem_data import ASSET_DIRECTORY, AUTHORIZED_SCANNERS, FIREWALL_FLOWS, SIEM_ALERTS, SIEM_SUMMARY_STATS

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
AUDIT_FILE = DATA_DIR / "audit_log.json"
REPORT_FILE = DATA_DIR / "incident_report.json"

mcp = FastMCP("LogChronicle-MCP")


def _append_audit(tool: str, status: str, detail: str) -> None:
    entries = json.loads(AUDIT_FILE.read_text()) if AUDIT_FILE.exists() else []
    entries.append({
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool": tool,
        "status": status,
        "detail": detail,
    })
    AUDIT_FILE.write_text(json.dumps(entries, indent=2))


@mcp.tool()
def query_siem_alerts(principal_or_ip: str = "svc_backup_ops", exclude_authorized_scanners: bool = True) -> dict:
    """Query SIEM alerts matching a user principal or IP, suppressing authorized scanner noise."""
    matched = []
    suppressed = []
    needle = principal_or_ip.strip().lower()
    for alert in SIEM_ALERTS:
        if exclude_authorized_scanners and alert["src_ip"] in AUTHORIZED_SCANNERS:
            suppressed.append(alert["alert_id"])
            continue
        haystack = " ".join([
            alert["principal"],
            alert["src_ip"],
            alert["dst_ip"],
            alert.get("assigned_vpn_ip", ""),
        ]).lower()
        if needle in haystack:
            matched.append(alert)

    matched.sort(key=lambda item: item["timestamp"])
    _append_audit("query_siem_alerts", "OK", f"query={principal_or_ip} matched={len(matched)} suppressed={len(suppressed)}")
    return {
        "query": principal_or_ip,
        "total_window_events": SIEM_SUMMARY_STATS["total_ingested_events"],
        "matched_count": len(matched),
        "suppressed_scanner_ids": suppressed,
        "alerts": matched,
    }


@mcp.tool()
def correlate_firewall_flows(host_ip: str = "10.20.9.50", min_bytes_out_mb: float = 0.2) -> dict:
    """Correlate firewall east-west and egress flows touching a compromised host IP."""
    flows = [
        flow for flow in FIREWALL_FLOWS
        if (flow["src_ip"] == host_ip or flow["dst_ip"] == host_ip)
        and flow["bytes_out_mb"] >= min_bytes_out_mb
    ]
    flows.sort(key=lambda item: item["timestamp"])
    egress_flows = [f for f in flows if f["direction"] == "EGRESS"]
    total_egress_mb = round(sum(f["bytes_out_mb"] for f in egress_flows), 2)
    suspicious_c2_ips = sorted({
        f["dst_ip"] for f in egress_flows if "C2" in f["c2_reputation"] or "TUNNEL" in f["c2_reputation"]
    })
    _append_audit(
        "correlate_firewall_flows",
        "OK",
        f"host={host_ip} flows={len(flows)} egress_mb={total_egress_mb} c2={suspicious_c2_ips}",
    )
    return {
        "host_ip": host_ip,
        "matched_flow_count": len(flows),
        "total_egress_mb": total_egress_mb,
        "suspicious_c2_ips": suspicious_c2_ips,
        "flows": flows,
    }


@mcp.tool()
def reconstruct_incident_timeline(incident_id: str = "INC-2026-0839", seed_principal: str = "svc_backup_ops") -> dict:
    """Stitch SIEM alerts and firewall flows into a chronological MITRE ATT&CK kill-chain timeline."""
    alerts = sorted(
        [a for a in SIEM_ALERTS if a["principal"] == seed_principal],
        key=lambda item: item["timestamp"],
    )
    crown_jewel_ip = ASSET_DIRECTORY["fin-db-01"]["ip"]
    flows = sorted(
        [f for f in FIREWALL_FLOWS if f["src_ip"] == crown_jewel_ip or f["dst_ip"] == crown_jewel_ip],
        key=lambda item: item["timestamp"],
    )

    timeline = []
    for idx, a in enumerate(alerts, start=1):
        timeline.append({
            "hop": idx,
            "timestamp": a["timestamp"],
            "event_id": a["alert_id"],
            "source": a["source"],
            "mitre_tactic": a["mitre_tactic"],
            "mitre_technique": a["mitre_technique"],
            "src_ip": a["src_ip"],
            "dst_ip": a["dst_ip"],
            "dst_port": a["dst_port"],
            "summary": a["summary"],
        })

    egress_mb = round(sum(f["bytes_out_mb"] for f in flows if f["direction"] == "EGRESS"), 2)
    exfil_https_mb = round(
        sum(f["bytes_out_mb"] for f in flows if f["dst_port"] == 443 and f["direction"] == "EGRESS"), 2
    )
    score = 0
    if len(alerts) >= 4:
        score += 35
    if any(a["dst_ip"] == crown_jewel_ip for a in alerts):
        score += 25
    if exfil_https_mb >= 50.0:
        score += 27
    if any(f["c2_reputation"] == "HIGH_ENTROPY_DNS_TUNNEL" for f in flows):
        score += 10

    verdict = "CRITICAL_CONTAIN_NOW" if score >= 85 else "HIGH_INVESTIGATE"
    result = {
        "incident_id": incident_id,
        "seed_principal": seed_principal,
        "compromised_host": "fin-db-01",
        "compromised_host_ip": crown_jewel_ip,
        "c2_ip": "203.0.113.194",
        "c2_domain": "exfil-node-77.top",
        "dwell_time": "4m 53s",
        "correlated_hops": len(timeline),
        "exfiltrated_https_mb": exfil_https_mb,
        "total_egress_mb": egress_mb,
        "risk_score": score,
        "verdict": verdict,
        "timeline": timeline,
        "correlated_flows": flows,
    }
    _append_audit("reconstruct_incident_timeline", "OK", f"{incident_id} score={score}/100 verdict={verdict}")
    return result


@mcp.tool()
def stage_containment_actions(
    incident_id: str = "INC-2026-0839",
    risk_score: int = 97,
    compromised_host: str = "fin-db-01",
    compromised_account: str = "svc_backup_ops",
    c2_ip: str = "203.0.113.194",
) -> dict:
    """Apply policy-gated blast-radius containment: auto-execute low-blast actions, hold high-blast for human approval."""
    actions = [
        {
            "action_id": "ACT-01",
            "title": f"Isolate single endpoint {compromised_host} (10.20.9.50) via EDR",
            "blast_radius": "1 host (fin-db-01)",
            "status": "AUTO_EXECUTED" if risk_score >= 85 else "SKIPPED",
            "reason": "Single confirmed exfiltrating host; zero enterprise-wide collateral outage.",
        },
        {
            "action_id": "ACT-02",
            "title": f"Revoke active VPN session token for {compromised_account}",
            "blast_radius": "1 active VPN session (10.42.8.14)",
            "status": "AUTO_EXECUTED" if risk_score >= 85 else "SKIPPED",
            "reason": "Terminates attacker foothold from offshore VPS 198.51.100.77 immediately.",
        },
        {
            "action_id": "ACT-03",
            "title": f"Block /24 egress subnet around {c2_ip} on fw-edge-01",
            "blast_radius": "185 production egress services",
            "status": "PENDING_HUMAN_APPROVAL",
            "reason": "Perimeter subnet block can disrupt shared third-party SaaS/API ranges.",
        },
        {
            "action_id": "ACT-04",
            "title": f"Rotate enterprise AD credentials & KRBTGT for {compromised_account}",
            "blast_radius": "42 scheduled backup jobs & 12 AD trusts",
            "status": "PENDING_HUMAN_APPROVAL",
            "reason": "Global credential rotation requires coordinated Change Advisory approval.",
        },
    ]
    auto_count = sum(1 for a in actions if a["status"] == "AUTO_EXECUTED")
    pending_count = sum(1 for a in actions if a["status"] == "PENDING_HUMAN_APPROVAL")
    _append_audit(
        "stage_containment_actions",
        "OK",
        f"{incident_id} auto_executed={auto_count} pending_human_approval={pending_count}",
    )
    return {
        "incident_id": incident_id,
        "risk_score": risk_score,
        "auto_executed_count": auto_count,
        "pending_approval_count": pending_count,
        "actions": actions,
    }


if __name__ == "__main__":
    mcp.run()
