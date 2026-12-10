import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


def test_export_trace_sections(tmp_path, monkeypatch):
    import export_trace as et
    from eval.scenarios import CASES
    monkeypatch.setattr(et, "OUT", tmp_path)
    case = next(c for c in CASES if c["id"] == "constraint_no_restarts")
    st, handoffs, approvals, sess = et.run_case(case)
    md = et.render(case, st, handoffs, approvals, sess)
    for section in ("## 1. Agent hand-offs", "## 2. Tool calls", "## 3. Events, decisions and replans",
                    "## 4. Human approvals", "## 5. Citations"):
        assert section in md
    assert "requirement_changed" in md and "failover_redis" in md and "[rb-redis-cache]" in md
    assert "FAN-OUT" in md
    assert all(line.startswith("|") for line in md.splitlines() if line.startswith("| ") or line.startswith("|-"))
