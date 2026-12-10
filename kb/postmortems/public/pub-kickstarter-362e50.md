---
doc_id: pub-kickstarter-362e50
title: "Public postmortem: Kickstarter (Uncategorized)"
type: postmortem
authority: public
company: "Kickstarter"
category: "Uncategorized"
source_url: https://web.archive.org/web/20170728131458/https://kickstarter.engineering/the-day-the-replication-died-e543ba45f262
services: []
---
# Kickstarter — Uncategorized

Primary DB became inconsistent with all replicas, which wasn't detected until a query failed. This was caused by a MySQL bug which sometimes caused `order by` to be ignored.

Source: https://web.archive.org/web/20170728131458/https://kickstarter.engineering/the-day-the-replication-died-e543ba45f262
