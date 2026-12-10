---
doc_id: pub-github-b1e6f2
title: "Public postmortem: GitHub (Database)"
type: postmortem
authority: public
company: "GitHub"
category: "Database"
source_url: https://github.blog/news-insights/company-news/february-service-disruptions-post-incident-analysis/
services: []
---
# GitHub — Database

The `mysql1` cluster experienced four ProxySQL meltdowns over nine days: an analytics query hitting the master instead of replicas, a planned promotion that recreated the failure, and then two load-driven incidents revealing that systemd had silently capped `LimitNOFILE` from 1,073,741,824 to 65,536 because of a kernel-level limit of 1,048,576. Total impact was 8h14m across the four incidents.

Source: https://github.blog/news-insights/company-news/february-service-disruptions-post-incident-analysis/
