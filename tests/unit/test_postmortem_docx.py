from pathlib import Path

from docx import Document

from app.tools import registry

ARGS = {"incident_id": "INC-DOCX", "title": "Checkout errors", "summary": "s", "impact": "i", "root_cause": "bad deploy (`deploy:x`)",
        "timeline": [{"t": "2026-03-14T14:14:00Z", "event": "error onset | pipe"}], "actions_taken": ["rollback_deploy checkout"],
        "evidence": ["errors 18x baseline"], "action_items": ["Add canary (TKT-1)"], "sources": ["rb-checkout-errors"],
        "lessons": ["l1"]}


def test_markdown_and_docx_are_written():
    res = registry.call("generate_postmortem", ARGS)
    assert res["ok"], res
    md, dx = Path(res["data"]["path"]), Path(res["data"]["docx_path"])
    assert md.suffix == ".md" and dx.suffix == ".docx" and md.parent.name == dx.parent.name == "postmortems" or md.parent == dx.parent
    doc = Document(str(dx))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Postmortem INC-DOCX: Checkout errors" in doc.paragraphs[0].text
    assert "bad deploy (deploy:x)" in text and "[rb-checkout-errors]" in text
    assert len(doc.tables) == 2 and doc.tables[0].rows[1].cells[0].text == "2026-03-14T14:14:00Z"
    assert doc.tables[1].rows[1].cells[1].text == "Add canary (TKT-1)"


def test_incident_id_cannot_escape_output_dir():
    res = registry.call("generate_postmortem", {**ARGS, "incident_id": "../../evil"})
    assert res["ok"] and "evil" in res["data"]["path"] and ".." not in Path(res["data"]["path"]).relative_to(Path(res["data"]["path"]).anchor).parts
