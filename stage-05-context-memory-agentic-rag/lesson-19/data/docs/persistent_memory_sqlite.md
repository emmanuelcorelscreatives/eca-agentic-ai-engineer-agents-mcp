id: DOC-05
title: Three-Tier Persistent Agent Memory with SQLite WAL
category: Architecture
tags: memory, sqlite, wal, persistence, session-state

In-RAM Python dictionaries vanish the moment a worker restarts.
Use SQLite in Write-Ahead Logging (WAL) mode to persist short-term session turns alongside a typed long-term preference store with full audit history.
Combine SQLite structured lookups with local semantic recall so agents remember user constraints across restarts.
