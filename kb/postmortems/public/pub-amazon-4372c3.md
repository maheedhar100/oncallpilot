---
doc_id: pub-amazon-4372c3
title: "Public postmortem: Amazon (Uncategorized)"
type: postmortem
authority: public
company: "Amazon"
category: "Uncategorized"
source_url: https://aws.amazon.com/message/5467D2/
services: []
---
# Amazon — Uncategorized

A "network disruption" caused metadata services to experience load that caused response times to exceed timeout values, causing storage nodes to take themselves down. Nodes that took themselves down continued to retry, ensuring that load on metadata services couldn't decrease.

Source: https://aws.amazon.com/message/5467D2/
