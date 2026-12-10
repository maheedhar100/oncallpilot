import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["LLM_MODEL"] = "fake"
os.environ.pop("SHOPSIM_URL", None)
os.environ.pop("FAULT_INJECT", None)
os.environ.pop("AUTONOMY_LEVEL", None)
os.environ["TICKETS_DB"] = str(Path(__import__("tempfile").mkdtemp()) / "tickets.db")
os.environ.pop("SLACK_WEBHOOK_URL", None)
os.environ["POSTMORTEM_DIR"] = str(Path(__import__("tempfile").mkdtemp()))


@pytest.fixture(autouse=True)
def _isolate():
    from app import llm
    from app.tools import registry, simclient
    from shopsim.model import ShopSim
    llm.set_model("fake")
    from app.hitl import autonomy
    autonomy.set_level(None)
    registry.set_faults({})
    simclient.set_sim(ShopSim())
    yield
    registry.set_faults({})
