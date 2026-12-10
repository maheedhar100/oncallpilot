---
doc_id: pub-google-9162f1
title: "Public postmortem: Google (Config Errors)"
type: postmortem
authority: public
company: "Google"
category: "Config Errors"
source_url: https://status.cloud.google.com/incidents/1xkAB1KmLrh5g3v9ZEZ7
services: []
---
# Google — Config Errors

Google’s Front End load balancing service experienced failures resulting in impact to several downstream Google Cloud services in Europe. From preliminary analysis, the root cause of the issue was caused by a new infrastructure feature triggering a latent issue within internal network load balancer code.

Source: https://status.cloud.google.com/incidents/1xkAB1KmLrh5g3v9ZEZ7
