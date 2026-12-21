# Payments API Incident Runbook

- Service Owner: Core Payments SRE Team
- P1 Response SLA: 15 minutes
- Disk Warning Threshold: 80 percent utilization
- Latency Alert Threshold: p95 above 500 ms triggers degraded state
- First Mitigation Step: Drain unhealthy replica and flush stale Redis session keys
- Escalation Channel: #ops-payments-p1
