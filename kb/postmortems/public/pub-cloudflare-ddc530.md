---
doc_id: pub-cloudflare-ddc530
title: "Public postmortem: Cloudflare (Config Errors)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Config Errors"
source_url: https://blog.cloudflare.com/cloudflare-outage-february-20-2026/
services: []
---
# Cloudflare — Config Errors

A bug in an automated cleanup task queried the Addressing API incorrectly, causing the system to interpret all BYOIP prefixes as pending deletion and systematically remove them.

Source: https://blog.cloudflare.com/cloudflare-outage-february-20-2026/
