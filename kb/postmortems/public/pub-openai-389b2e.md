---
doc_id: pub-openai-389b2e
title: "Public postmortem: OpenAI (Uncategorized)"
type: postmortem
authority: public
company: "OpenAI"
category: "Uncategorized"
source_url: https://web.archive.org/web/20240426015133/https://openai.com/blog/march-20-chatgpt-outage
services: []
---
# OpenAI — Uncategorized

Queues for requests and responses in a Redis cache became corrupted and out of sequence, leading to some requests revealing other people's user data to some users, including app activity data and some billing info.

Source: https://web.archive.org/web/20240426015133/https://openai.com/blog/march-20-chatgpt-outage
