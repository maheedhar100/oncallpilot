---
doc_id: pub-amazon-11948c
title: "Public postmortem: Amazon (Uncategorized)"
type: postmortem
authority: public
company: "Amazon"
category: "Uncategorized"
source_url: https://aws.amazon.com/message/11201/
services: []
---
# Amazon — Uncategorized

Scaling the front-end cache fleet for Kinesis caused all of the servers in the fleet to exceed the maximum number of threads allowed by an operating system configuration. Multiple critical downstream services affected, from Cognito to Lambda to CloudWatch.

Source: https://aws.amazon.com/message/11201/
