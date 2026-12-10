---
doc_id: pub-heroku-bbd1b8
title: "Public postmortem: Heroku (Uncategorized)"
type: postmortem
authority: public
company: "Heroku"
category: "Uncategorized"
source_url: https://engineering.heroku.com/blogs/2017-02-15-filesystem-corruption-on-heroku-dynos/
services: []
---
# Heroku — Uncategorized

An upgrade silently disabled a check that was meant to prevent filesystem corruption in running containers. A subsequent deploy caused filesystem corruption in running containers.

Source: https://engineering.heroku.com/blogs/2017-02-15-filesystem-corruption-on-heroku-dynos/
