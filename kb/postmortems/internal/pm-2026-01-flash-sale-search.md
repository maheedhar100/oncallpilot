---
doc_id: pm-2026-01-flash-sale-search
title: "Postmortem PM-2026-01: Winter sale traffic saturated search; rate limiting hurt customers"
type: postmortem
services: [search, inventory, web]
owner: sre
last_reviewed: 2026-01-22
avoid: [enable_rate_limit]
remediations:
  - when: {kind: saturation}
    action: scale_service
    target: "{service}"
    params: {replicas: 12}
    rationale: "Campaign traffic is real demand: add replicas instead of shedding it."
---
# Postmortem PM-2026-01: Winter sale traffic saturated search; rate limiting hurt customers

## Summary
During the winter sale launch, search p95 latency rose above 2 seconds. The responder applied the edge rate limit from the
traffic-spike runbook. It returned HTTP 429 to paying customers, and the error rate went from 2% to 20%.

## Root cause
Legitimate campaign traffic from tens of thousands of distinct client IPs (utm_campaign set), not a bot.

## Resolution
Scaling search to 12 replicas brought latency back within the SLO within 4 minutes.

## Lessons
- Check whether the load is legitimate before shedding it: look for `utm_campaign` and a wide spread of client IPs in the logs.
- Do not use `enable_rate_limit` during a marketing campaign.
