---
doc_id: rb-incident-comms
title: "Process: Incident communications and severity"
type: process
services: ["*"]
owner: sre
last_reviewed: 2026-01-05
---
# Process: Incident communications and severity

## Severity
- **SEV1:** checkout or payments fully unavailable, or site-wide errors above 5%.
- **SEV2:** a significant degradation of checkout, payments or cart (errors above 2% or latency 3x the SLO).
- **SEV3:** a minor or partial degradation with a workaround available.

## Status updates
Post the first update within 15 minutes and then every 30 minutes until resolved. Status updates need incident
commander approval before posting. Template: *What is affected, since when, what we are doing, next update time.*
Do not speculate about the root cause in customer-facing updates.

## Postmortems
SEV1 and SEV2 incidents need a blameless postmortem within 5 business days, with action items that have owners.
