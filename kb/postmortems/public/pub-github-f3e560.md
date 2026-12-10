---
doc_id: pub-github-f3e560
title: "Public postmortem: GitHub (Conflicts)"
type: postmortem
authority: public
company: "GitHub"
category: "Conflicts"
source_url: https://github.blog/news-insights/company-news/github-availability-report-october-2020/
services: []
---
# GitHub — Conflicts

During routine ZooKeeper reprovisioning, replacement hosts were added too quickly and elected a second leader, creating two distinct ZooKeeper clusters. A Kafka broker for the background-job system connected to the new cluster and elected itself controller, so two Kafka clusters served conflicting state to clients; ~10% of background-job writes failed over 2h32m.

Source: https://github.blog/news-insights/company-news/github-availability-report-october-2020/
