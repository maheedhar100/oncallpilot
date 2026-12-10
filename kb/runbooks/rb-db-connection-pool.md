---
doc_id: rb-db-connection-pool
title: "Runbook: orders-db connection pool exhaustion"
type: runbook
services: [orders-db, checkout, inventory, payments]
owner: data-platform
last_reviewed: 2025-04-02
avoid: [restart_service, scale_service]
remediations:
  - when: {kind: db_hog}
    action: pause_job
    target: "{client}"
    params: {}
    rationale: "Pausing the connection-hogging job releases its connections immediately."
---
# Runbook: orders-db connection pool exhaustion

## Symptoms
`orders-db active connections > 90% of max (200)`. Services log `could not acquire connection from pool`
and checkout returns 503s or times out.

## Do NOT restart application pods
Restarting checkout/inventory or scaling them out creates a **reconnect storm**: every new pod opens its full
pool at once, the database hits `too many connections`, and the outage gets worse (see PM-2025-03).
Do not restart orders-db either: it drops every in-flight order.

## Diagnosis
1. Break down active connections by client (`db_connections` grouped by client).
2. Look in `pg_stat_activity` for sessions that are `idle in transaction`.
3. Batch jobs such as `report-exporter` are the usual offenders.

## Mitigation
Pause the offending job (`pause_job <job>`). Its connections are released within a minute. Then file a ticket
to move the job to the read replica.

## Verification
Active connections under 120 and the checkout error rate back to normal.
