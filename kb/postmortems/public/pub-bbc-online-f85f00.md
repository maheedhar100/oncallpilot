---
doc_id: pub-bbc-online-f85f00
title: "Public postmortem: BBC Online (Uncategorized)"
type: postmortem
authority: public
company: "BBC Online"
category: "Uncategorized"
source_url: https://www.bbc.co.uk/blogs/internet/entries/a37b0470-47d4-3991-82bb-a7d5b8803771
services: []
---
# BBC Online — Uncategorized

In July 2014, BBC Online experienced a very long outage of several of its popular online services including the BBC iPlayer. When the database backend was overloaded, it had started to throttle requests from various services. Services that hadn't cached the database responses locally began timing out and eventually failed completely.

Source: https://www.bbc.co.uk/blogs/internet/entries/a37b0470-47d4-3991-82bb-a7d5b8803771
