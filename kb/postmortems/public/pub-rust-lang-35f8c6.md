---
doc_id: pub-rust-lang-35f8c6
title: "Public postmortem: rust-lang (Config Errors)"
type: postmortem
authority: public
company: "rust-lang"
category: "Config Errors"
source_url: https://blog.rust-lang.org/inside-rust/2023/02/08/dns-outage-portmortem.html
services: []
---
# rust-lang — Config Errors

On Wednesday, 2023-01-25 at 09:15 UTC, we deployed changes to the production infrastructure for crates.io. During the deployment, the DNS record for static.crates.io failed to resolve for an estimated time of 10-15 minutes. It was due to the fact that both certificates and DNS records were re-created during the downtime.

Source: https://blog.rust-lang.org/inside-rust/2023/02/08/dns-outage-portmortem.html
