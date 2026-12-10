---
doc_id: pub-cloudflare-fb1741
title: "Public postmortem: Cloudflare (Config Errors)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Config Errors"
source_url: https://blog.cloudflare.com/route-leak-incident-january-22-2026/
services: []
---
# Cloudflare — Config Errors

An automated routing policy configuration error removed prefix list filters from BGP export policies in Cloudflare's Miami router, causing it to advertise internal IPv6 prefixes to external peers and resulting in a route leak lasting 25 minutes.

Source: https://blog.cloudflare.com/route-leak-incident-january-22-2026/
