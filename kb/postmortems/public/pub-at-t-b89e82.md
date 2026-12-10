---
doc_id: pub-at-t-b89e82
title: "Public postmortem: AT&T (Uncategorized)"
type: postmortem
authority: public
company: "AT&T"
category: "Uncategorized"
source_url: https://users.csc.calpoly.edu/~jdalbey/SWE/Papers/att_collapse.html
services: []
---
# AT&T — Uncategorized

A bad line of C code introduced a race hazard which in due course collapsed the phone network. After a planned outage, the quickfire resumption messages triggered the race, causing more reboots which retriggered the problem. "The problem repeated iteratively throughout the 114 switches in the network, blocking over 50 million calls in the nine hours it took to stabilize the system." From 1990.

Source: https://users.csc.calpoly.edu/~jdalbey/SWE/Papers/att_collapse.html
