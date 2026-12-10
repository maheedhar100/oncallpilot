---
doc_id: pub-amazon-3c4d87
title: "Public postmortem: Amazon (Hardware/Power Failures)"
type: postmortem
authority: public
company: "Amazon"
category: "Hardware/Power Failures"
source_url: https://aws.amazon.com/message/656481/
services: []
---
# Amazon — Hardware/Power Failures

Utility power was lost at a São Paulo AZ; during failover a breaker opened in front of one generator and a second generator independently failed mechanically, leaving the remaining healthy generators overloaded so they also shut down. The site's automated power-control system then malfunctioned, forcing operators to bring generators online manually. After power was restored, a network technician brought a device back up with a bad config that advertised an invalid route, degrading internet connectivity for both AZs in SA-EAST-1 for ~20 minutes.

Source: https://aws.amazon.com/message/656481/
