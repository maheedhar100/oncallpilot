---
doc_id: pub-joyent-605c15
title: "Public postmortem: Joyent (Uncategorized)"
type: postmortem
authority: public
company: "Joyent"
category: "Uncategorized"
source_url: https://web.archive.org/web/20220528044329/https://www.joyent.com/blog/manta-postmortem-7-27-2015
services: []
---
# Joyent — Uncategorized

Operations on Manta were blocked because a lock couldn't be obtained on their PostgreSQL metadata servers. This was due to a combination of PostgreSQL's transaction wraparound maintenance taking a lock on something, and a Joyent query that unnecessarily tried to take a global lock.

Source: https://web.archive.org/web/20220528044329/https://www.joyent.com/blog/manta-postmortem-7-27-2015
