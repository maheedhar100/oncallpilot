---
doc_id: pub-github-e9c683
title: "Public postmortem: GitHub (Config Errors)"
type: postmortem
authority: public
company: "GitHub"
category: "Config Errors"
source_url: https://github.blog/news-insights/company-news/github-availability-report-february-2026/
services: []
---
# GitHub — Config Errors

A telemetry gap caused security policies to be auto-applied to backend storage accounts in GitHub's underlying compute provider, blocking access to critical VM metadata. All VM create/delete/reimage operations failed, taking out Actions hosted runners in every region, Codespaces, Copilot coding agent, CodeQL, Dependabot, GitHub Enterprise Importer, and Pages for ~5h53m.

Source: https://github.blog/news-insights/company-news/github-availability-report-february-2026/
