---
doc_id: pub-cloudflare-54a220
title: "Public postmortem: Cloudflare (Hardware/Power Failures)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Hardware/Power Failures"
source_url: https://blog.cloudflare.com/major-data-center-power-failure-again-cloudflare-code-orange-tested/
services: []
---
# Cloudflare — Hardware/Power Failures

Incorrectly set breaker coordination settings within the cascade safety breakers at Cloudflare's Portland data center caused a complete power loss that bypassed all redundant power paths.

Source: https://blog.cloudflare.com/major-data-center-power-failure-again-cloudflare-code-orange-tested/
