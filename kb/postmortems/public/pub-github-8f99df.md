---
doc_id: pub-github-8f99df
title: "Public postmortem: GitHub (Database)"
type: postmortem
authority: public
company: "GitHub"
category: "Database"
source_url: https://github.blog/2022-03-23-an-update-on-recent-service-disruptions/
services: []
---
# GitHub — Database

Peak-hour load on the shared `mysql1` cluster repeatedly exhausted ProxySQL connections over a week, requiring four primary failovers plus an emergency index and proactive throttling of webhooks and Actions. Memory profiling turned on to debug performance later triggered another connection failure, requiring yet another failover.

Source: https://github.blog/2022-03-23-an-update-on-recent-service-disruptions/
