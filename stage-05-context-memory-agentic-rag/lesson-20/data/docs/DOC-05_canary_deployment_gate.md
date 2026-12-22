# DOC-05: Canary Rollout & Automated Rollback Gate
Document-ID: DOC-05

## §1.1 Progressive Traffic Shifting
Production deployments follow a 3-stage canary ramp: 5% then 25% then 100% traffic.
Each canary stage must bake for at least 10m with synthetic health probes enabled.
Manual overrides require two senior SRE approvals recorded in the release ticket.

## §2.1 Automated Rollback Thresholds
Trigger an immediate automated rollback if canary HTTP 5xx errors exceed 1.5%.
Also abort and rollback if p99 latency climbs above 850ms for 3 consecutive minutes.
Freeze non-emergency feature releases whenever monthly error budget drops below 10%.
