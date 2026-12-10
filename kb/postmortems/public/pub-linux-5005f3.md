---
doc_id: pub-linux-5005f3
title: "Public postmortem: Linux (Time)"
type: postmortem
authority: public
company: "Linux"
category: "Time"
source_url: https://web.archive.org/web/20220320100036/https://lkml.org/lkml/2012/7/1/203
services: []
---
# Linux — Time

When a leap second occurred, `CLOCK_REALTIME` was rewound by one second. This was not done via a mechanism that would update `hrtimer base.offset`. This meant that when a timer interrupt happened, TIMER_ABSTIME CLOCK_REALTIME timers got expired one second early, including timers set for less than one second. This caused applications that used sleep for less than one second in a loop to spinwait without sleeping, causing high load on many systems. This caused a large number of web services to go down in 2012.

Source: https://web.archive.org/web/20220320100036/https://lkml.org/lkml/2012/7/1/203
