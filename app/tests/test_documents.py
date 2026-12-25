"""Bestehende Dokumentation aus Word und HTML: Lesen, Zuordnen, Übernehmen."""
import asyncio
import json

import pytest
from conftest import make_zip, write

import documents
import sheets

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
STYLES = f'<w:styles {W}><w:style w:styleId="H1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style><w:style w:styleId="Meine"><w:name w:val="Eigene"/><w:basedOn w:val="H1"/></w:style>' \
         '<w:style w:styleId="Cap"><w:name w:val="caption"/></w:style><w:style w:styleId="T1"><w:name w:val="toc 1"/></w:style></w:styles>'


def p(text: str, style: str = "", more: str = "") -> str:
    return f'<w:p><w:pPr>{f"""<w:pStyle w:val="{style}"/>""" if style else ""}{more}</w:pPr><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def cell(text: str, more: str = "") -> str:
    return f"<w:tc><w:tcPr>{more}</w:tcPr>{p(text)}</w:tc>"


def word(body: str, **files) -> bytes:
    rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Target="media/a.png"/><Relationship Id="r2" Target="https://a.test/x" TargetMode="External"/></Relationships>'
    return make_zip({"word/document.xml": f"<w:document {W}><w:body>{body}</w:body></w:document>", "word/styles.xml": STYLES, "word/_rels/document.xml.rels": rels, "word/media/a.png": PNG, **files})


def test_word():
    merged = f'<w:tbl><w:tr>{cell("A")}{cell("B")}{cell("C")}</w:tr><w:tr>{cell("links", "<w:vMerge w:val=\"restart\"/>")}{cell("breit", "<w:gridSpan w:val=\"2\"/>")}</w:tr><w:tr>{cell("", "<w:vMerge/>")}{cell("x")}{cell("y")}</w:tr></w:tbl>'
    body = p("Inhalt 3", "T1") + p("Vorwort") + p("Sicherung", "Meine") + p("Preis 5*3*2 und [x]") + p("1. kein Listenpunkt") + \
        '<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Wichtig</w:t></w:r><w:r><w:t>: siehe </w:t></w:r><w:hyperlink r:id="r2"><w:r><w:t>hier</w:t></w:r></w:hyperlink><w:del><w:r><w:delText>weg</w:delText></w:r></w:del><w:ins><w:r><w:t> neu</w:t></w:r></w:ins></w:p>' + \
        p("Tabelle 3: Plan", "Cap") + merged + '<w:p><w:r><w:drawing><a:blip r:embed="r1"/></w:drawing></w:r></w:p>' + p("Abbildung 1: Ablauf", "Cap")
    found, notes = documents.read("Handbuch.docx", word(body), 10 ** 7)
    assert [f["title"] for f in found] == [documents.BEFORE, "Sicherung"] and found[0]["text"] == "Vorwort"
    text = found[1]["text"]
    assert "\\1. kein Listenpunkt" in text and "**Wichtig**: siehe [hier](https://a.test/x) neu" in text and "weg" not in text
    assert documents._same("Preis 5*3*2 und [x]") == "Preis 5*3*2 und [x]" and "Preis 5" in text
    table = found[1]["tables"][0]
    assert table["caption"] == "Plan" and table["head"] == 1 and table["rows"][1] == [{"t": "links", "r": 2}, {"t": "breit", "c": 2}, None] and table["rows"][2][0] is None
    assert "titel: Ablauf" in text and found[1]["images"] == {"@1": PNG} and any("Löschungen" in n for n in notes)


def test_html_with_pictures():
    page = '<title>Shop</title><nav>Menü</nav><h1>Rechte</h1><p>Eins<p>Zwei <b>fett</b><ul><li>a<ul><li>b</ul></ul><ol><li>c<li>d</ol><script>alert(1)</script><table><tr><th>A<th>B<tr><td colspan=2>x</table><pre>a\n  b</pre><img src="bilder/a.png" alt="Plan"><img src="https://fremd.test/x.png">'
    found, notes = documents.read("doku.zip", make_zip({"doku/index.html": page, "doku/bilder/a.png": PNG}), 10 ** 7)
    assert found[0]["text"].split("\n\n")[:4] == ["Eins", "Zwei **fett**", "- a\n  - b", "1. c\n2. d"]
    assert "alert" not in str(found) and "Menü" not in str(found) and "```\na\n  b\n```" in found[0]["text"]
    assert found[0]["tables"][0]["rows"][1] == [{"t": "x", "c": 2}, None] and len(found[0]["images"]) == 1 and "fremd.test" in notes[0]


@pytest.mark.parametrize("name, data", [("a.doc", b"x"), ("a.pdf", b"x"), ("a.docx", b"kaputt"), ("a.zip", make_zip({"x.txt": "x"})), ("a.html", b"<p> </p>"), ("a.html", b"<div>" * 5000 + b"x"),
                                        ("a.docx", make_zip({"word/document.xml": '<!DOCTYPE x [<!ENTITY a "aaaa">]><x>&a;</x>'}))])
def test_unreadable(name, data):
    with pytest.raises(documents.DocumentError):
        documents.read(name, data, 10 ** 6)


def test_a_huge_archive_stops():
    with pytest.raises(documents.DocumentError):
        documents.read("a.docx", make_zip({"word/document.xml": "x" * 5000}), 1000)


def load(client, project, name="alt.docx"):
    body = p("Backup", "H1") + p("Jede Nacht um 2 Uhr.") + f'<w:tbl><w:tr>{cell("Was")}{cell("Wann")}</w:tr><w:tr>{cell("Datenbank")}{cell("nachts")}</w:tr></w:tbl>' + \
        '<w:p><w:r><w:drawing><a:blip r:embed="r1"/></w:drawing></w:r></w:p>' + p("Händler", "H1") + p("Frau Muster betreut die Händler.")
    answer = client.post(f"{project}/document", files={"file": (name, word(body))})
    assert answer.status_code == 200, answer.text
    asyncio.run(sheets._explain(project.split("/")[-1]))
    return answer.json()["sheet"]["id"]


def test_the_way_into_the_book(client, project, fake_llm, member):
    fake_llm.answer = '{"abschnitt": "kern-administration", "grund": "Es geht um Zuständigkeiten."}'
    own = {"caption": "", "head": 1, "widths": [], "wide": False, "rows": [[{"t": "X"}], [{"t": "Y"}]]}
    write(client, project, "kern-backup", "Schon da.", tables=[own])
    here = f"{project}/sheets/{load(client, project)}"
    rows = client.get(here).json()["rows"]
    assert [(r["topic"], r["state"], r["filled"]) for r in rows] == [("kern-backup", "open", True), ("kern-administration", "open", False)]
    assert rows[1]["note"] == "Es geht um Zuständigkeiten." and len(fake_llm.requests) == 1   # gleicher Titel braucht keine KI
    assert member("Lea", kern=2).post(f"{here}/take", json={"rows": [rows[0]["id"]]}).status_code == 404
    assert client.post(f"{here}/take", json={"rows": [r["id"] for r in rows]}).json() == {"count": 2}
    edit = client.get(project).json()["edits"]["kern-backup"]
    assert edit["text"].startswith("Schon da.\n\n## Backup\n\nJede Nacht um 2 Uhr.\n\n[Tabelle 2]\n\n```bild\ndatei: ") and len(edit["tables"]) == 2
    image = edit["text"].split("datei: ")[1][:32]
    assert client.get(f"{project}/books/kern/images/{image}").content == PNG
    assert [r["state"] for r in client.get(here).json()["rows"]] == ["done", "done"]
    # Dieselbe Datei noch einmal: Alles steht schon da
    again = client.get(f"{project}/sheets/{load(client, project)}").json()
    assert [r["state"] for r in again["rows"]] == ["done", "done"] and json.dumps(again)


def test_without_ai(client, project, fake_llm):
    fake_llm.status = 500
    rows = client.get(f"{project}/sheets/{load(client, project)}").json()["rows"]
    assert rows[0]["topic"] == "kern-backup" and rows[1]["topic"] == "" and rows[1]["search"] == "done"
