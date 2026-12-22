# DOC-03: Incident Response SLA & PagerDuty Escalation Policy
Document-ID: DOC-03

## §1.1 Severity Response & Acknowledgment SLAs
SEV-1 production outages require PagerDuty acknowledgment within 5m and active mitigation within 30m.
SEV-2 degraded service incidents require acknowledgment within 15m and mitigation within 2h.
Every SEV-1 incident requires a blameless written postmortem published within 48h of resolution.

## §2.1 Executive Bridge & Status Page Cadence
Trigger the executive incident bridge automatically if customer impact exceeds 20m.
Publish external status page updates every 15m until all affected regions return to green.
Incident commanders must assign a dedicated communications lead before joining customer calls.
