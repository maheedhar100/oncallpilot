---
doc_id: rb-checkout-errors
title: "Runbook: Checkout elevated 5xx error rate"
type: runbook
services: [checkout, web]
owner: checkout-team
last_reviewed: 2026-01-12
remediations:
  - when: {kind: deploy, service: checkout}
    action: rollback_deploy
    target: "{service}"
    params: {to_version: "{previous_version}"}
    rationale: "Fastest safe mitigation when errors start right after a checkout release."
  - when: {kind: deploy, service: checkout}
    action: set_feature_flag
    target: checkout.discount_engine_v2
    params: {value: false}
    rationale: "Kill switch for the discount engine v2 code path; use when rollback is undesirable (e.g. bundled DB migration)."
---
# Runbook: Checkout elevated 5xx error rate

## Symptoms
Alert `checkout 5xx error rate above 2%`. Customers see "Something went wrong" on the confirm-order page.
Web tier shows `upstream checkout returned 500`.

## Diagnosis
1. Check the deploy history for checkout in the last 2 hours. Compare the error onset with the deploy time.
2. Search checkout logs for new exception signatures that carry the new `version=` tag (KeyError, TypeError).
3. Check dependencies (payments, inventory, orders-db, cart) for their own alerts. If orders-db connection
   alerts are firing, switch to the DB connection pool runbook instead.

## Mitigation
- If a release correlates with the onset and new exceptions reference the new version: **roll back** checkout
  to the previous version.
- Checkout features since v2.10 ship behind flags. Turning off `checkout.discount_engine_v2` disables the new
  discount path without a rollback.
- Restarting checkout does not fix code defects and only adds noise.

## Verification
Error rate back under 1% for 5 minutes and the alert has cleared.
