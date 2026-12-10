---
doc_id: pub-cloudflare-44ef83
title: "Public postmortem: Cloudflare (Config Errors)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Config Errors"
source_url: https://blog.cloudflare.com/cloudflare-incident-march-21-2025/
services: []
---
# Cloudflare — Config Errors

During credential rotation, the R2 engineering team accidentally deployed new storage credentials to the default environment instead of production by omitting the --env production flag, causing the R2 Gateway to fail authentication once old credentials were removed.

Source: https://blog.cloudflare.com/cloudflare-incident-march-21-2025/
