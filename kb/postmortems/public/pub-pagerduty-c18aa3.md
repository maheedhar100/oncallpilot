---
doc_id: pub-pagerduty-c18aa3
title: "Public postmortem: PagerDuty (Uncategorized)"
type: postmortem
authority: public
company: "PagerDuty"
category: "Uncategorized"
source_url: https://web.archive.org/web/20211019062735/https://www.pagerduty.com/blog/outage-post-mortem-april-13-2013/
services: []
---
# PagerDuty — Uncategorized

In April 2013, PagerDuty, a cloud service proving application uptime monitoring and real-time notifications, suffered an outage when two of its three independent cloud deployments in different data centers began experiencing connectivity issues and high network latency. It was found later that the two independent deployments shared a common peering point which was experiencing network instability. While the third deployment was still operational, PagerDuty's applications failed to establish quorum due to to high network latency and hence failed in their ability to send notifications.

Source: https://web.archive.org/web/20211019062735/https://www.pagerduty.com/blog/outage-post-mortem-april-13-2013/
