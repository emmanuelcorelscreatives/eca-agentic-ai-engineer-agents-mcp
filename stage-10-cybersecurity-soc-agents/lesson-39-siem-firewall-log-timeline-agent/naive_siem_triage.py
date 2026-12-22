"""Failure-First Demo: Naive high-severity-only SIEM alert filter (NO correlation)."""

from siem_data import SIEM_ALERTS, SIEM_SUMMARY_STATS


def run_naive_triage() -> dict:
    paged = []
    ignored = []
    for alert in SIEM_ALERTS:
        if alert["severity"] in ("HIGH", "CRITICAL"):
            paged.append(alert)
        else:
            ignored.append(alert)

    return {
        "total_events_ingested": SIEM_SUMMARY_STATS["total_ingested_events"],
        "paged_count": len(paged),
        "ignored_count": len(ignored),
        "paged_ids": [a["alert_id"] for a in paged],
        "ignored_ids": [a["alert_id"] for a in ignored],
        "missed_exfiltration_mb": 84.6,
    }


def main() -> None:
    print("=== NAIVE SIEM TRIAGE (HIGH/CRITICAL ONLY — NO CORRELATION) ===")
    print(f"Window: {SIEM_SUMMARY_STATS['window_label']} | Events Ingested: {SIEM_SUMMARY_STATS['total_ingested_events']:,}")
    print("-" * 72)

    paged = [a for a in SIEM_ALERTS if a["severity"] in ("HIGH", "CRITICAL")]
    ignored = [a for a in SIEM_ALERTS if a["severity"] not in ("HIGH", "CRITICAL")]

    print(f"[PAGE SOC ON-CALL] {len(paged)} alerts matched severity >= HIGH:")
    for a in paged:
        print(f"  -> {a['alert_id']} [{a['severity']}] {a['category']} | {a['src_ip']} -> {a['dst_ip']}:{a['dst_port']} ({a['action']})")

    print(f"\n[SILENTLY DROPPED] {len(ignored)} LOW/MEDIUM alerts ignored:")
    for a in ignored:
        print(f"  xx {a['alert_id']} [{a['severity']}] {a['category']} | user={a['principal']} | {a['src_ip']} -> {a['dst_ip']}:{a['dst_port']}")

    print("-" * 72)
    print("FAILURE SUMMARY:")
    print("  1. Wasted analyst time on 2 harmless alerts (blocked SYN scan + authorized Qualys scanner).")
    print("  2. MISSED all 4 hops of INC-2026-0839 (VPN breach -> AD recon -> SMB pivot -> 84.6 MB C2 exfiltration).")


if __name__ == "__main__":
    main()
