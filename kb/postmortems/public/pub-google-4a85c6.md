---
doc_id: pub-google-4a85c6
title: "Public postmortem: Google (Config Errors)"
type: postmortem
authority: public
company: "Google"
category: "Config Errors"
source_url: https://status.cloud.google.com/incidents/6PM5mNd43NbMqjCZ5REh
services: []
---
# Google — Config Errors

Google Cloud Networking experienced issues with Google Cloud Load Balancing (GCLB) service resulting in impact to several downstream Google Cloud services. Impacted customers observed Google 404 errors on their websites. From preliminary analysis, the root cause of the issue was a latent bug in a network configuration service which was triggered during routine system operation.

Source: https://status.cloud.google.com/incidents/6PM5mNd43NbMqjCZ5REh
