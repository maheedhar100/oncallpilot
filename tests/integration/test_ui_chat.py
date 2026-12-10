"""The console's single chat input: enabled when idle, starts an incident, adds a requirement mid-incident, root level."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

UI = str(Path(__file__).resolve().parents[2] / "ui" / "streamlit_app.py")


def test_chat_input_idle_start_and_requirement_change():
    at = AppTest.from_file(UI, default_timeout=180)
    at.run()
    assert not at.exception and len(at.chat_input) == 1 and at.chat_input[0].disabled is False
    at.sidebar.text_input[0].set_value("fake")
    at.sidebar.selectbox[0].select("redis_cache_failure")
    at.chat_input[0].set_value("Cart page is very slow and erroring, redis cache alerts firing").run()
    sess = at.session_state["sess"]
    assert not at.exception and sess.pending["action"] == "restart_service"
    assert len(at.chat_input) == 1 and at.chat_input[0].disabled is False
    assert all(len(t.chat_input) == 0 for t in at.tabs), "chat input must be root level, not inside a tab"
    at.chat_input[0].set_value("No restarts please, we are at peak traffic").run()
    sess = at.session_state["sess"]
    assert "no_restarts" in sess.state["constraints"]
    assert [r["reason"] for r in sess.state["replans"]] == ["requirement_changed"]
    assert sess.pending["action"] == "failover_redis"
    next(b for b in at.button if b.label == "Approve").click().run()
    next(b for b in at.button if b.label == "Post").click().run()
    assert at.session_state["sess"].state["phase"] == "closed" and not at.exception
    assert at.chat_input[0].disabled is False  # still usable after the incident closes
