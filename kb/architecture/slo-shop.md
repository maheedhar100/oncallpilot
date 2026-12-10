---
doc_id: slo-shop
title: "SLOs: Shop critical user journeys"
type: slo
services: [checkout, payments, cart, inventory, web]
owner: sre
last_reviewed: 2026-01-15
---
# SLOs: Shop critical user journeys

## Checkout
Availability 99.9% (5xx below 0.1% of requests over 28 days). p95 latency 800 ms.

## Payments
Payment success rate of 99.5% or higher, excluding card declines. p95 latency 1.5 s.

## Cart
p95 latency 150 ms. Cache hit rate 90% or higher.

## Inventory
p95 latency 300 ms.

## Error budget policy
Once 50% of the monthly budget is burned, feature releases need SRE sign-off.
