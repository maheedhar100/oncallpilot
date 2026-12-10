---
doc_id: pub-slack-3dc1aa
title: "Public postmortem: Slack (Uncategorized)"
type: postmortem
authority: public
company: "Slack"
category: "Uncategorized"
source_url: https://web.archive.org/web/20181208123409/https://slackhq.com/this-was-not-normal-really
services: []
---
# Slack — Uncategorized

A combination of factor results in a large number of Slack's users being disconnected to the server. The subsequent massive disconnection-reconnection process exceeded the database capacity and caused cascading connection failures, leading to 5% of Slack's users not being able to connect to the server for up to 2 hours.

Source: https://web.archive.org/web/20181208123409/https://slackhq.com/this-was-not-normal-really
