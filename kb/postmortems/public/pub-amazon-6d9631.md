---
doc_id: pub-amazon-6d9631
title: "Public postmortem: Amazon (Conflicts)"
type: postmortem
authority: public
company: "Amazon"
category: "Conflicts"
source_url: https://aws.amazon.com/message/101925/
services: []
---
# Amazon — Conflicts

A latent race condition in DynamoDB's DNS management left the regional endpoint `dynamodb.us-east-1.amazonaws.com` with an empty record. Two redundant "DNS Enactor" processes raced when one was unusually delayed; a second Enactor applied a newer plan and ran cleanup while the first overwrote the regional endpoint with a stale older plan, which the cleanup process then deleted. The DynamoDB outage cascaded into EC2 (DWFM "congestive collapse"), Network Load Balancer health-check flapping, and Lambda for ~15 hours.

Source: https://aws.amazon.com/message/101925/
