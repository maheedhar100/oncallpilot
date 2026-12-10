---
doc_id: pub-google-450814
title: "Public postmortem: Google (Hardware/Power Failures)"
type: postmortem
authority: public
company: "Google"
category: "Hardware/Power Failures"
source_url: https://status.cloud.google.com/incident/compute/15056#5719570367119360
services: []
---
# Google — Hardware/Power Failures

Successive lightning strikes on their European datacenter (europe-west1-b) caused loss of power to Google Compute Engine storage systems within that region. I/O errors were observed on a subset of Standard Persistent Disks (HDDs) and permanent data loss was observed on a small fraction of those.

Source: https://status.cloud.google.com/incident/compute/15056#5719570367119360
