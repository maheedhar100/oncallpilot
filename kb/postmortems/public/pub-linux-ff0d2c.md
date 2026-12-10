---
doc_id: pub-linux-ff0d2c
title: "Public postmortem: Linux (Time)"
type: postmortem
authority: public
company: "Linux"
category: "Time"
source_url: https://web.archive.org/web/20220427012208/https://lkml.org/lkml/2009/1/2/373
services: []
---
# Linux — Time

Leap second code was called from the timer interrupt handler, which held `xtime_lock`. That code did a `printk` to log the leap second. `printk` wakes up `klogd`, which can sometimes try to get the time, which waits on `xtime_lock`, causing a deadlock.

Source: https://web.archive.org/web/20220427012208/https://lkml.org/lkml/2009/1/2/373
