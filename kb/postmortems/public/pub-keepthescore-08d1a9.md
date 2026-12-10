---
doc_id: pub-keepthescore-08d1a9
title: "Public postmortem: Keepthescore (Config Errors)"
type: postmortem
authority: public
company: "Keepthescore"
category: "Config Errors"
source_url: https://web.archive.org/web/20201101133510/https://keepthescore.co/blog/posts/deleting_the_production_database/
services: []
---
# Keepthescore — Config Errors

Engineers deleted the production database by accident. Database is a managed database from DigitalOcean with backups once a day. 30 minutes after the disaster, it went back online, however 7 hours of scoreboard data was gone forever.

Source: https://web.archive.org/web/20201101133510/https://keepthescore.co/blog/posts/deleting_the_production_database/
