# ThreatPulse SOC Triage Report — BATCH-407
- **Affected Host:** FIN-WS-019
- **Total IOCs Triaged:** 4
- **Critical Escalated:** 3
- **False Positives Suppressed:** 1
- **Firewall Blocks Pending Human Approval:** 2

## Correlated Campaigns
- **CMP-2026-SHADOWDROP**: login-microsoft-sec.support, 185.220.101.44, 9b74c9897bac770ffc029102a200c5de | MITRE ATT&CK: T1566.002, T1071.001, T1041, T1059.001, T1105

## Staged Response Actions
- 151.101.1.69 -> **SUPPRESS_ALERT** (AUTO_EXECUTED) — Allowlisted CDN (Fastly Global CDN)
- login-microsoft-sec.support -> **EDGE_FIREWALL_BLOCK** (PENDING_HUMAN_APPROVAL) — Requires human-in-the-loop sign-off to prevent accidental self-DoS
- 185.220.101.44 -> **EDGE_FIREWALL_BLOCK** (PENDING_HUMAN_APPROVAL) — Requires human-in-the-loop sign-off to prevent accidental self-DoS
- 9b74c9897bac770ffc029102a200c5de -> **EDR_QUARANTINE_HOST** (AUTO_EXECUTED) — Confirmed malware dropper (ShadowDrop Loader)
