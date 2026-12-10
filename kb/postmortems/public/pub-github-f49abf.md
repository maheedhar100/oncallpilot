---
doc_id: pub-github-f49abf
title: "Public postmortem: GitHub (Database)"
type: postmortem
authority: public
company: "GitHub"
category: "Database"
source_url: https://github.blog/news-insights/company-news/github-availability-report-may-2021/
services: []
---
# GitHub — Database

A foreign key on the scoped-tokens table hit max INT32, causing high failure rates for Actions and Pages and breaking scoped-token Git operations for 9h48m. Mitigation required a long-running schema migration to INT64. Linting that would have caught the column predated the column itself; one Action briefly received unauthorized access grants that were then revoked.

Source: https://github.blog/news-insights/company-news/github-availability-report-may-2021/
