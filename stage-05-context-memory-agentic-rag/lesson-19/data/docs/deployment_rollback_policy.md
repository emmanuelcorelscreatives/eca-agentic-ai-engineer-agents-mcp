id: DOC-06
title: Production Canary Rollout & Automated Rollback Policy
category: Deployment Policy
tags: deployment, canary, rollback, 5xx, error-budget, slo

Every production release rolls out through a 10% canary stage for 15 minutes before full promotion.
Automated rollback triggers immediately if the canary exceeds a 2.0% HTTP 5xx error rate over any 5-minute window, or if P99 latency doubles against baseline.
Traffic shifts back to the previous green revision within 60 seconds, and an engineering postmortem is required within 48 hours.
