---
doc_id: pm-2025-05-scraper-bot
title: "Postmortem PM-2025-05: Scraper bot saturated inventory"
type: postmortem
services: [inventory]
owner: sre
last_reviewed: 2025-05-27
remediations:
  - when: {kind: saturation, service: inventory}
    action: enable_rate_limit
    target: inventory
    params: {rps_per_client: 50}
    rationale: "Edge rate limit for the scraper's IP range resolved saturation."
---
# Postmortem PM-2025-05: Scraper bot saturated inventory

## Summary
A price-scraping bot sent about 10x normal traffic to `/api/inventory/*`. Inventory thread pools saturated, and
p95 latency for product pages and checkout rose above 2 seconds.

## What went wrong
A config-only inventory deploy had happened 15 minutes earlier. Responders spent 25 minutes rolling it back,
which had no effect. The latency rise had actually **started before** the deploy.

## Lessons
- Check the anomaly onset against the deploy time before you roll back.
- Check rps against the baseline and look for a dominant client in the logs.
