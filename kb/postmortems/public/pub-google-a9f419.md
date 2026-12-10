---
doc_id: pub-google-a9f419
title: "Public postmortem: Google (Uncategorized)"
type: postmortem
authority: public
company: "Google"
category: "Uncategorized"
source_url: https://gist.github.com/jomo/2bae3821acb433d0446d
services: []
---
# Google — Uncategorized

A mail system emailed people more than 20 times. This happened because mail was sent with a batch cron job that sent mail to everyone who was marked as waiting for mail. This was a non-atomic operation and the batch job didn't mark people as not waiting until all messages were sent.

Source: https://gist.github.com/jomo/2bae3821acb433d0446d
