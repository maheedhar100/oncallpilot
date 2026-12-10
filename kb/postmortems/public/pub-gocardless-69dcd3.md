---
doc_id: pub-gocardless-69dcd3
title: "Public postmortem: GoCardless (Conflicts)"
type: postmortem
authority: public
company: "GoCardless"
category: "Conflicts"
source_url: https://gocardless.com/blog/zero-downtime-postgres-migrations-the-hard-parts/
services: []
---
# GoCardless — Conflicts

All queries on a critical PostgreSQL table were blocked by the combination of an extremely fast database migration and a long-running read query, causing 15 seconds of downtime.

Source: https://gocardless.com/blog/zero-downtime-postgres-migrations-the-hard-parts/
