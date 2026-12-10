---
doc_id: pm-2025-03-db-pool-restart
title: "Postmortem PM-2025-03: Restart turned DB pool exhaustion into a SEV1"
type: postmortem
services: [orders-db, checkout]
owner: data-platform
last_reviewed: 2025-03-30
avoid: [restart_service, scale_service]
---
# Postmortem PM-2025-03: Restart turned DB pool exhaustion into a SEV1

## Summary
A long-running analytics export held most of the orders-db connections. To clear errors, on-call restarted
checkout. The new pods opened their pools at the same time and created a reconnect storm. The database then refused
all connections and a SEV2 became a 50-minute SEV1.

## Root cause
The `report-exporter` job opened one connection per cursor and kept its transactions idle.

## Lessons
- Never restart or scale out clients during pool exhaustion. Find and stop the connection hog.
- The connections-by-client breakdown identifies the hog in under a minute.
