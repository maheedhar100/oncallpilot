---
doc_id: rb-rollback-procedure
title: "Runbook: Deploy rollback procedure"
type: runbook
services: ["*"]
owner: platform-team
last_reviewed: 2026-02-03
remediations:
  - when: {kind: deploy}
    action: rollback_deploy
    target: "{service}"
    params: {to_version: "{previous_version}"}
    rationale: "Standard rollback to the last known-good version."
---
# Runbook: Deploy rollback procedure

## When to roll back
Roll back when the anomaly **starts after** the deploy and the new version shows new errors. Correlation is not
causation: if the metric was already degrading before the deploy started, the deploy is very unlikely to be
the cause. Config-only or logging-only changes are rarely the cause of latency or saturation incidents.

## How
Use `rollback_deploy <service> to_version=<previous>`. Rollbacks take about 3 minutes and need incident
commander approval during an incident.

## Verify
Watch the alerting metric for 5 minutes after the rollback completes. If it does not recover, the deploy was
not the cause: resume the investigation and do not roll back further versions blindly.
