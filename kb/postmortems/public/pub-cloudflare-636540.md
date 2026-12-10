---
doc_id: pub-cloudflare-636540
title: "Public postmortem: Cloudflare (Config Errors)"
type: postmortem
authority: public
company: "Cloudflare"
category: "Config Errors"
source_url: https://blog.cloudflare.com/18-november-2025-outage/
services: []
---
# Cloudflare — Config Errors

On 18 Nov. 2025, a change in permissions in a database in Cloudflare's bot-detection systems caused a file to be output that exceeded the limits of the software that runs that system. That file was propagated througout Cloudflare's network, causing a systemwide outage.

Source: https://blog.cloudflare.com/18-november-2025-outage/
