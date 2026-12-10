---
doc_id: pub-amazon-07e144
title: "Public postmortem: Amazon (Hardware/Power Failures)"
type: postmortem
authority: public
company: "Amazon"
category: "Hardware/Power Failures"
source_url: https://aws.amazon.com/message/67457/
services: []
---
# Amazon — Hardware/Power Failures

Bad weather caused power failures throughout AWS US East. A single backup generator failed to deliver stable power when power switched over to backup and the generator was loaded. This is despite having passed a load tests two months earlier, and passing weekly power-on tests.

Source: https://aws.amazon.com/message/67457/
