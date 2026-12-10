---
doc_id: pub-arpanet-564002
title: "Public postmortem: ARPANET (Hardware/Power Failures)"
type: postmortem
authority: public
company: "ARPANET"
category: "Hardware/Power Failures"
source_url: https://datatracker.ietf.org/doc/html/rfc789.html
services: []
---
# ARPANET — Hardware/Power Failures

A malfunctioning IMP ([Interface Message Processor](https://en.wikipedia.org/wiki/Interface_Message_Processor)) corrupted routing data, software recomputed checksums propagating bad data with good checksums, incorrect sequence numbers caused buffers to fill, full buffers caused loss of keepalive packets and nodes took themselves off the network. From 1980.

Source: https://datatracker.ietf.org/doc/html/rfc789.html
