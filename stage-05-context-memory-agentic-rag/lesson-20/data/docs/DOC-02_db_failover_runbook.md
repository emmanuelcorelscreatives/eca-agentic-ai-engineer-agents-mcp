# DOC-02: PostgreSQL Failover & Connection Pool Recovery
Document-ID: DOC-02

## §1.1 Connection Pool Exhaustion (ERR_POOL_4092)
Error code ERR_POOL_4092 indicates PgBouncer client saturation on the primary cluster.
Keep PostgreSQL max_connections at 500 and PgBouncer default_pool_size at 45 per shard.
Terminate idle-in-transaction queries older than 120s before restarting worker pods.

## §2.1 Primary Failover SLA & Promotion
Production PostgreSQL failover enforces an RPO of 5s and an RTO of 45s.
Promote the synchronous standby using pg_ctl promote and verify replication lag is 0ms.
Update the read-write DNS CNAME and confirm write health checks pass within 15s.
