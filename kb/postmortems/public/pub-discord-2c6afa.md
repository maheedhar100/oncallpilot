---
doc_id: pub-discord-2c6afa
title: "Public postmortem: Discord (Uncategorized)"
type: postmortem
authority: public
company: "Discord"
category: "Uncategorized"
source_url: https://status.discordapp.com/incidents/dj3l6lw926kl
services: []
---
# Discord — Uncategorized

A flapping service lead to a thundering herd reconnecting to it once it came up. This lead to a cascading error where frontend services ran out of memory due to internal queues filling up.

Source: https://status.discordapp.com/incidents/dj3l6lw926kl
