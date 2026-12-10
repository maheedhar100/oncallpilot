import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.tools import registry

APPROVED = {"approved": True}
ARGS = {"incident_id": "INC-S1", "status": "mitigating", "message": "checkout degraded; rollback in progress"}


class Hook(BaseHTTPRequestHandler):
    got: list = []
    code = 200

    def do_POST(self):
        Hook.got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(Hook.code)
        self.end_headers()

    def log_message(self, *a):
        pass


@pytest.fixture
def hook(monkeypatch):
    Hook.got, Hook.code = [], 200
    srv = HTTPServer(("127.0.0.1", 0), Hook)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("SLACK_WEBHOOK_URL", f"http://127.0.0.1:{srv.server_port}/services/SECRET/TOKEN")
    yield Hook
    srv.shutdown()


def test_no_webhook_is_noop():
    res = registry.call("post_status_update", ARGS, approval=APPROVED)
    assert res["ok"] and res["data"]["slack"] == {"enabled": False, "sent": False}


def test_slack_still_requires_approval(hook):
    res = registry.call("post_status_update", ARGS)
    assert res["error"]["type"] == "approval_required" and hook.got == []


def test_slack_post_when_configured(hook):
    res = registry.call("post_status_update", ARGS, approval=APPROVED)
    assert res["ok"] and res["data"]["slack"] == {"enabled": True, "sent": True}
    assert "INC-S1" in hook.got[0]["text"] and "rollback in progress" in hook.got[0]["text"]


def test_slack_failure_does_not_fail_update_or_leak_url(hook):
    hook.code = 500
    res = registry.call("post_status_update", ARGS, approval=APPROVED)
    assert res["ok"] and res["data"]["posted"] and res["data"]["slack"]["sent"] is False
    assert "SECRET" not in json.dumps(res)
