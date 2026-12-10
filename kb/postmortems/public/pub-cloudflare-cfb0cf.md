---
doc_id: pub-cloudflare-cfb0cf
title: "Public postmortem: Cloudflare (Config Errors)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Config Errors"
source_url: https://blog.cloudflare.com/cloudflare-incident-on-october-30-2023/
services: []
---
# Cloudflare — Config Errors

A deployment tool bug caused the production environment to reference a staging build version, routing traffic to an unauthorized endpoint returning HTTP 401 errors, cascading failures across Workers KV, Pages, Access, and Turnstile.

Source: https://blog.cloudflare.com/cloudflare-incident-on-october-30-2023/
