---
doc_id: pub-google-97c67a
title: "Public postmortem: Google (Uncategorized)"
type: postmortem
authority: public
company: "Google"
category: "Uncategorized"
source_url: https://status.cloud.google.com/incidents/mREMLwZFe3FuLLn3zfTw
services: []
---
# Google — Uncategorized

On 13 October 2022 23:30 US/Pacific, there was an unexpected increase of incoming and logging traffic combined with a bug in Google’s internal streaming RPC library that triggered a deadlock and caused the Write API Streaming frontend to be overloaded. And BigQuery Storage WriteAPI observed elevated error rates in the US Multi-Region for a period of 5 hours.

Source: https://status.cloud.google.com/incidents/mREMLwZFe3FuLLn3zfTw
