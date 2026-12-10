---
doc_id: pub-incident-io-1eb8c1
title: "Public postmortem: incident.io (Database)"
type: postmortem
authority: public
company: "incident.io"
category: "Database"
source_url: https://incident.io/blog/database-performance
services: []
---
# incident.io — Database

Two weeks of intermittent app timeouts, with traces showing requests waiting up to 20s for a connection from Go's `database/sql` pool, but contention spread across many endpoints rather than a single slow query. After 24 deploys' worth of fixes (materialized views, indexes, lock timeouts, async Slack-webhook handling, and a custom `ngrok/sqlmw` middleware to attribute connection-pool hold time per operation), the root cause turned out to be an unnecessary transaction wrapping every Slack modal submission — many small fast transactions were in aggregate exhausting the pool.

Source: https://incident.io/blog/database-performance
