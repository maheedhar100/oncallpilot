---
doc_id: pub-cloudflare-2a54fb
title: "Public postmortem: Cloudflare (Config Errors)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Config Errors"
source_url: https://blog.cloudflare.com/cloudflare-incident-on-february-6-2025/
services: []
---
# Cloudflare — Config Errors

Human error during abuse remediation inadvertently disabled the R2 Gateway service instead of a specific endpoint, due to insufficient validation safeguards in admin tooling.

Source: https://blog.cloudflare.com/cloudflare-incident-on-february-6-2025/
