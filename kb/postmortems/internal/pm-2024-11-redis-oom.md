---
doc_id: pm-2024-11-redis-oom
title: "Postmortem PM-2024-11: cart-redis OOM and failed Sentinel failover"
type: postmortem
services: [cart, cart-redis]
owner: cart-team
last_reviewed: 2024-11-18
remediations:
  - when: {kind: dependency, dep: cart-redis}
    action: failover_redis
    target: cart-redis
    params: {}
    rationale: "Manual replica promotion restored service."
---
# Postmortem PM-2024-11: cart-redis OOM and failed Sentinel failover

## Summary
The cart-redis primary was OOM-killed after session keys grew without a TTL. Sentinel did not fail over because
one Sentinel was down and quorum was lost. Carts fell back to the database and latency rose 20x.

## Resolution
We promoted the replica manually (`failover_redis cart-redis`).

## Lessons
Monitor Sentinel quorum. Set a TTL on session keys.
