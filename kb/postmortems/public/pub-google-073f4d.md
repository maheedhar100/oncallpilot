---
doc_id: pub-google-073f4d
title: "Public postmortem: Google (Conflicts)"
type: postmortem
authority: public
company: "Google"
category: "Conflicts"
source_url: https://status.cloud.google.com/incident/compute/17003#5660850647990272
services: []
---
# Google — Conflicts

Many changes to a rarely modified load balancer were applied through a very slow code path. This froze all public addressing changes for ~2 hours.

Source: https://status.cloud.google.com/incident/compute/17003#5660850647990272
