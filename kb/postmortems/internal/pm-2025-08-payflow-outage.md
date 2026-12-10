---
doc_id: pm-2025-08-payflow-outage
title: "Postmortem PM-2025-08: PayFlow regional outage"
type: postmortem
services: [payments]
owner: payments-team
last_reviewed: 2025-08-21
remediations:
  - when: {kind: dependency, dep: payflow}
    action: set_feature_flag
    target: payments.provider
    params: {value: zenpay}
    rationale: "Route card payments to the ZenPay backup provider (the only supported failover since 2025-08)."
---
# Postmortem PM-2025-08: PayFlow regional outage

## Summary
On 2025-08-14 our primary payment gateway, PayFlow, returned 503s for 47 minutes. Payment success fell to about 55%.

## What went wrong
Responders followed the payments runbook and tried `failover_gateway legacy-gw`. The call failed because
LegacyGW's contract had lapsed, which cost 20 minutes. **LegacyGW was fully decommissioned on 2025-08-19.**

## Resolution
We failed over to ZenPay, the new contracted backup provider, by setting the feature flag
`payments.provider=zenpay`. Payment success recovered within 3 minutes.

## Action items
- Update the payments gateway runbook to remove LegacyGW (OPEN, owner: payments-team).
- Restarting payments does not help with upstream gateway errors.
