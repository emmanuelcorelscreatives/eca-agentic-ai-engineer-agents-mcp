id: DOC-01
title: Database Connection Pool Exhaustion Runbook (ERR_POOL_4092)
category: Runbook
tags: database, postgres, pgbouncer, err_pool_4092, connection-pool

When services emit error code ERR_POOL_4092, the PostgreSQL connection pooler (PgBouncer) has exhausted all active backend slots.
Root causes include leaked transactions left in idle_in_transaction state or sudden worker autoscaling bursts exceeding max_client_conn=2000.
Immediate remediation:
1. Run pg_stat_activity inspection to identify sessions stuck longer than 30 seconds.
2. Enforce idle_in_transaction_session_timeout=30s and pool_mode=transaction in PgBouncer.
3. Cap per-pod SQLAlchemy pool_size=10 and max_overflow=5 before redeploying workers.
