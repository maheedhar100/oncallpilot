---
doc_id: pub-appnexus-9555de
title: "Public postmortem: AppNexus (Uncategorized)"
type: postmortem
authority: public
company: "AppNexus"
category: "Uncategorized"
source_url: https://web.archive.org/web/20250505112812/https://medium.com/xandr-tech/2013-09-17-outage-postmortem-586b19ae4307
services: []
---
# AppNexus — Uncategorized

A double free revealed by a database update caused all "impression bus" servers to crash simultaneously. This wasn't caught in staging and made it into production because a time delay is required to trigger the bug, and the staging period didn't have a built-in delay.

Source: https://web.archive.org/web/20250505112812/https://medium.com/xandr-tech/2013-09-17-outage-postmortem-586b19ae4307
