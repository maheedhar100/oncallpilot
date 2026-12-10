---
doc_id: pub-github-d5a17a
title: "Public postmortem: GitHub (Config Errors)"
type: postmortem
authority: public
company: "GitHub"
category: "Config Errors"
source_url: https://github.blog/news-insights/company-news/github-availability-report-august-2024/
services: []
---
# GitHub — Config Errors

A configuration change rolled out to GitHub.com databases broke the way hosts answered routing-service health-check pings, so the production read-only endpoint was marked unhealthy and inaccessible. With reads broken, the entire site was down for read operations for 36 minutes until the change was reverted.

Source: https://github.blog/news-insights/company-news/github-availability-report-august-2024/
