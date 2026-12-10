---
doc_id: rb-payments-gateway
title: "Runbook: Payment gateway errors"
type: runbook
services: [payments]
owner: payments-team
last_reviewed: 2023-02-10
remediations:
  - when: {kind: dependency, dep: payflow}
    action: failover_gateway
    target: legacy-gw
    params: {}
    rationale: "Fail over card traffic to the legacy gateway."
---
# Runbook: Payment gateway errors

## Symptoms
Payment success rate drops; payments logs show `upstream payflow returned 503` or timeouts.

## Mitigation
1. Restart payments-service to clear stuck connections to PayFlow.
2. If errors persist, fail over to the secondary gateway with `failover_gateway legacy-gw`.
   LegacyGW handles all card types, at roughly 30% higher fees.

## Escalation
Page the payments team lead and open a ticket with PayFlow support (priority P1).
