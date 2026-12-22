id: DOC-13
title: Cache Stampede & Redis LRU Eviction Incident (INC-8841)
category: Incident Report
tags: redis, cache, inc-8841, stampede, lru, ttl

Incident INC-8841 occurred when synchronized cache key expirations triggered a thundering herd against upstream Postgres replicas.
Resolution added random TTL jitter (+/- 15%), single-flight request coalescing for hot keys, and Prometheus alerts when Redis memory fragmentation exceeds 1.5x.
