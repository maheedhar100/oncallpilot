---
doc_id: pub-cloudflare-be08b6
title: "Public postmortem: Cloudflare (Uncategorized)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Uncategorized"
source_url: https://blog.cloudflare.com/cloudflare-service-outage-june-12-2025/
services: []
---
# Cloudflare — Uncategorized

Workers KV relies on a central data store for its source of truth; a failure of the third-party cloud provider backing that store caused a complete outage for cold reads and writes.

Source: https://blog.cloudflare.com/cloudflare-service-outage-june-12-2025/
