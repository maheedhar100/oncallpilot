---
doc_id: pub-cloudflare-e740c5
title: "Public postmortem: Cloudflare (Config Errors)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Config Errors"
source_url: https://blog.cloudflare.com/cloudflare-incident-on-june-20-2024/
services: []
---
# Cloudflare — Config Errors

A newly deployed DDoS mitigation rule exposed a latent bug in the rate-limiting system where flawed cookie validation logic caused HTTP request handler processes to enter infinite loops consuming 100% CPU, propagating across data centers.

Source: https://blog.cloudflare.com/cloudflare-incident-on-june-20-2024/
