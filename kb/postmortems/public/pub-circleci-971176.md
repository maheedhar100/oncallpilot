---
doc_id: pub-circleci-971176
title: "Public postmortem: CircleCI (Uncategorized)"
type: postmortem
authority: public
company: "CircleCI"
category: "Uncategorized"
source_url: https://circleci.statuspage.io/incidents/hr0mm9xmm3x6
services: []
---
# CircleCI — Uncategorized

A GitHub outage and recovery caused an unexpectedly large incoming load. For reasons that aren't specified, a large load causes CircleCI's queue system to slow down, in this case to handling one transaction per minute.

Source: https://circleci.statuspage.io/incidents/hr0mm9xmm3x6
