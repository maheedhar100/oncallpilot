---
doc_id: arch-overview
title: "Architecture: Shop service map"
type: architecture
services: ["*"]
owner: platform-team
last_reviewed: 2026-02-01
---
# Architecture: Shop service map

## Services
- **web** (frontend BFF) calls checkout, cart, search and inventory.
- **checkout** calls payments, inventory, orders-db and cart.
- **payments** calls the PayFlow gateway (primary; external), with ZenPay as the backup provider, and orders-db.
- **cart** stores sessions in cart-redis (a primary and one replica, managed by Sentinel).
- **inventory** reads stock levels from orders-db.
- **report-exporter** is a cron batch job that reads orders-db every 4 hours.

## Datastores
orders-db is PostgreSQL with max_connections 200. cart-redis is Redis 7 with Sentinel.
