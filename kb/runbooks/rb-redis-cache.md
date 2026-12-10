---
doc_id: rb-redis-cache
title: "Runbook: cart-redis cache failure"
type: runbook
services: [cart, cart-redis]
owner: cart-team
last_reviewed: 2026-02-20
remediations:
  - when: {kind: dependency, dep: cart-redis}
    action: restart_service
    target: cart-redis
    params: {}
    rationale: "Option A: restart the failed primary. Fast, but the cache starts cold."
  - when: {kind: dependency, dep: cart-redis}
    action: failover_redis
    target: cart-redis
    params: {}
    rationale: "Option B: promote the replica. Use this when restarts are not allowed or the primary keeps getting OOM-killed."
---
# Runbook: cart-redis cache failure

## Symptoms
Cart cache hit rate collapses and cart logs show `connection refused` to `cart-redis-0`. Cart falls back to
orders-db, so latency rises and orders-db load grows.

## Diagnosis
Check cart logs for redis connection errors and cart-redis logs for OOM kills and Sentinel failover status.

## Mitigation
- **Option A:** restart the primary (`restart_service cart-redis`). Takes about 1 minute; the cache starts cold.
- **Option B:** promote the replica (`failover_redis cart-redis`). Prefer this during peak traffic or when a
  change freeze forbids restarts.

## Verification
Cache hit rate above 85% within 5 minutes.
