---
doc_id: rb-traffic-spike
title: "Runbook: Traffic spike / service saturation"
type: runbook
services: ["*"]
owner: sre
last_reviewed: 2025-11-08
remediations:
  - when: {kind: saturation}
    action: enable_rate_limit
    target: "{service}"
    params: {rps_per_client: 50}
    rationale: "Per-client rate limit at the edge sheds abusive or bot traffic without hurting real users."
  - when: {kind: saturation}
    action: scale_service
    target: "{service}"
    params: {replicas: 12}
    rationale: "Scale out when the extra traffic is legitimate (e.g. a marketing campaign)."
---
# Runbook: Traffic spike / service saturation

## Symptoms
Latency rises together with CPU above 85% and requests per second far above baseline. Logs show worker or thread
pool saturation.

## Diagnosis
1. Compare current rps with the baseline. A ratio above 3x is a spike.
2. Look in the logs for a dominant client, user agent or IP range (scrapers, retry storms).

## Mitigation
- Bot or abusive client: `enable_rate_limit <service> rps_per_client=50`.
- Legitimate traffic: `scale_service <service> replicas=12`.

## Verification
p95 latency back under the SLO and CPU under 70%.
