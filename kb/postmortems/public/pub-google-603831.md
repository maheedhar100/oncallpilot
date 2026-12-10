---
doc_id: pub-google-603831
title: "Public postmortem: Google (Config Errors)"
type: postmortem
authority: public
company: "Google"
category: "Config Errors"
source_url: https://status.cloud.google.com/incident/storage/19002
services: []
---
# Google — Config Errors

A configuration change intended to address an uptick in demand for metadata storage, which overloaded part of the blob lookup system, which caused a cascading failure with user-visible service impact to Gmail, Google Photos, Google Drive, and other GCP services dependent on blob storage.

Source: https://status.cloud.google.com/incident/storage/19002
