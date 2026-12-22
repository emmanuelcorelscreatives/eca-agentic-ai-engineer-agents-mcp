# DOC-08: Quarterly Multi-Region Disaster Recovery Drills
Document-ID: DOC-08

## §1.1 Regional Failover & Chaos GameDays
Engineering runs quarterly Chaos GameDays simulating full us-east-1 to eu-central-1 failover.
Every DR drill requires at least 2 on-call engineers plus an observer logging recovery timings.

## §2.1 Backup Integrity Verification
Nightly snapshots verify SHA-256 checksums before marking a restore point production-ready.
Restore verification tests boot an isolated staging cluster every Sunday at 03:00 UTC.
