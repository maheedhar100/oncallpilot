---
doc_id: pub-cloudflare-d9d302
title: "Public postmortem: Cloudflare (Config Errors)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Config Errors"
source_url: https://blog.cloudflare.com/5-december-2025-outage/
services: []
---
# Cloudflare — Config Errors

A configuration change to disable an internal WAF testing tool propagated globally without a gradual rollout, triggering a Lua exception in the proxy's rulesets module that caused HTTP 500 errors for customers using the Cloudflare Managed Ruleset.

Source: https://blog.cloudflare.com/5-december-2025-outage/
