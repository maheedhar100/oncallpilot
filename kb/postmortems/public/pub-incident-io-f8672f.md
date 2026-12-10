---
doc_id: pub-incident-io-f8672f
title: "Public postmortem: incident.io (Uncategorized)"
type: postmortem
authority: public
company: "incident.io"
category: "Uncategorized"
source_url: https://incident.io/blog/intermittent-downtime
services: []
---
# incident.io — Uncategorized

A bad event (poison pill) in the async workers queue triggered unhandled panics that repeatedly crashed the app. This combined poorly with Heroku infrastructure, making it difficult to find the source of the problem. Applied mitigations that are generally interesting to people running web services, such as catching corner cases of Go panic recovery and splitting work by type/class to improve reliability.

Source: https://incident.io/blog/intermittent-downtime
