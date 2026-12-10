---
doc_id: pub-github-12a533
title: "Public postmortem: GitHub (Database)"
type: postmortem
authority: public
company: "GitHub"
category: "Database"
source_url: https://github.blog/news-insights/company-news/addressing-githubs-recent-availability-issues/
services: []
---
# GitHub — Database

May 9: a connection-saturation config rollout to the Git database triggered a failover; the rollback then failed due to an internal infrastructure error, causing >10h of degraded pull-request/push consistency. May 10: an inefficient GitHub App permissions API endpoint with a retry-on-timeout caller produced a 7× write-latency spike on the auth-token cluster, peaking at 76% token-issuance failure. May 11: a Git database crash auto-failed-over but the read replicas weren't reattached, leaving the primary unable to serve full read load.

Source: https://github.blog/news-insights/company-news/addressing-githubs-recent-availability-issues/
