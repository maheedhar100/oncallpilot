---
doc_id: pub-mailgun-40a1dc
title: "Public postmortem: Mailgun (Uncategorized)"
type: postmortem
authority: public
company: "Mailgun"
category: "Uncategorized"
source_url: https://status.mailgun.com/incidents/p9nxxql8g9rh
services: []
---
# Mailgun — Uncategorized

Secondary MongoDB servers became overloaded and while troubleshooting accidentally pushed a change that sent all secondary traffic to the primary MongoDB server, overloading it as well and exacerbating the problem.

Source: https://status.mailgun.com/incidents/p9nxxql8g9rh
