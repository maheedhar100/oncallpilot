"""Stakeholder communications (approval-gated). Always writes the comms log; additionally posts to Slack when
SLACK_WEBHOOK_URL is set (the URL is a secret: never logged, returned or put in error messages)."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import httpx

from app import config
from app.tools.registry import register


def _slack(entry: dict) -> dict:
    url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if not url:
        return {"enabled": False, "sent": False}
    icon = {"resolved": ":white_check_mark:", "mitigating": ":construction:"}.get(entry["status"], ":rotating_light:")
    text = f"{icon} *[{entry['incident_id']}] {entry['status'].upper()}* ({entry['audience']})\n{entry['message']}"
    try:
        r = httpx.post(url, json={"text": text}, timeout=5.0)
        r.raise_for_status()
        return {"enabled": True, "sent": True}
    except Exception as e:  # never leak the webhook URL through the exception text
        return {"enabled": True, "sent": False, "error": f"{type(e).__name__}"
                + (f" HTTP {e.response.status_code}" if isinstance(e, httpx.HTTPStatusError) else "")}


@register("post_status_update", "Post a status update to the comms log (and Slack if configured). Requires approval.",
          timeout_s=8, retries=1, approval_required=True)
def post_status_update(incident_id: str, status: str, message: str, audience: str = "internal") -> dict:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "incident_id": incident_id,
             "audience": audience, "status": status, "message": message}
    with open(config.COMMS_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return {"posted": True, "log": str(config.COMMS_LOG), "slack": _slack(entry), **entry}
