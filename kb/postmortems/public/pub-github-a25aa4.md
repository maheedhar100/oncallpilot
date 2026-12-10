---
doc_id: pub-github-a25aa4
title: "Public postmortem: GitHub (Conflicts)"
type: postmortem
authority: public
company: "GitHub"
category: "Conflicts"
source_url: https://blog.github.com/2018-10-30-oct21-post-incident-analysis/
services: []
---
# GitHub — Conflicts

A 43 second network partition during maintenance caused MySQL master failover, but the new master didn't have several seconds of writes propogated to it because of cross-continent latency. 24+ hours of restoration work to maintain data integrity.

Source: https://blog.github.com/2018-10-30-oct21-post-incident-analysis/
