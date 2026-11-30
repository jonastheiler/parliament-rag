from parliament_rag.data import build, clean_html


def test_clean_html_keeps_paragraphs():
    html = "<p>Der Bundesrat&#xa0;wird <b>beauftragt</b>.</p><p>  Zweiter   Absatz</p>"
    assert clean_html(html) == "Der Bundesrat wird beauftragt.\n\nZweiter Absatz"


def test_clean_html_handles_missing_text():
    assert clean_html(None) == ""


def test_build_drops_duplicate_businesses():
    record = {
        "id": 20243206,
        "number": "24.3206",
        "type": {"key": "MOTION"},
        "submission": {"date": "2024-03-14"},
        "title": "Titel",
        "texts": {"submittedText": "<p>Text</p>", "statementOfReasons": None},
        "response": {"proposal": {"name": "Ablehnung"}, "text": "<p>Antwort</p>"},
        "authors": {"assemblyMembers": [], "organ": []},
        "currentStatus": {"name": "Erledigt"},
    }
    df = build([record, record])
    assert len(df) == 1
    assert df.loc[0, "type"] == "Motion"
    assert df.loc[0, "answer"] == "Antwort"
