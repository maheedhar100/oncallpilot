---
doc_id: pub-heroku-7f3563
title: "Public postmortem: Heroku (Database)"
type: postmortem
authority: public
company: "Heroku"
category: "Database"
source_url: https://status.heroku.com/incidents/2558
services: []
---
# Heroku — Database

At 15:05 UTC on June 8, 2023, a database error occurred where a foreign key used a smaller data type than the primary key that it referenced. This error caused an overflow when the primary key exceeded the allowable value, resulting in an inability to create new authorizations within Heroku. This error also prevented customers from creating new deployments. The oncall operations then triggered the Heroku API full outage.

Source: https://status.heroku.com/incidents/2558
