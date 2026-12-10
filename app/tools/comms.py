"""Stakeholder communications (approval-gated)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from app import config
from app.tools.registry import register


@register("post_status_update", "Post a status update to the status page / #incidents (requires approval).",
          timeout_s=4, retries=1, approval_required=True)
def post_status_update(incident_id: str, status: str, message: str, audience: str = "internal") -> dict:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "incident_id": incident_id,
             "audience": audience, "status": status, "message": message}
    with open(config.COMMS_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return {"posted": True, "log": str(config.COMMS_LOG), **entry}
