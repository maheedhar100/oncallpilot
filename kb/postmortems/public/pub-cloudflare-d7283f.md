---
doc_id: pub-cloudflare-d7283f
title: "Public postmortem: Cloudflare (Uncategorized)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Uncategorized"
source_url: https://blog.cloudflare.com/cloudflare-incident-on-august-21-2025/
services: []
---
# Cloudflare — Uncategorized

A single customer's traffic surge from AWS us-east-1 saturated Cloudflare's peering links; AWS's BGP prefix withdrawals to mitigate congestion paradoxically rerouted traffic to already-strained alternate paths, compounded by a pre-existing half-capacity link failure and insufficient DCI capacity.

Source: https://blog.cloudflare.com/cloudflare-incident-on-august-21-2025/
