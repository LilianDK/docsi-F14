"""Verzeichnisse: Tabellennummern, Abbildungen und Abkürzungen je Buch, in Release und Export."""
import sqlite3

import config
import database as db
import figures
import tables
from conftest import release, write
from test_sphinx_export import FRONT, build

import sphinx_export

IDS = [c * 32 for c in "abcd"]


def term(client, project, i, short, word, note="", avoid=()):
    assert client.put(f"{project}/terms/{IDS[i]}", json={"short": short, "word": word, "note": note, "avoid": list(avoid)}).status_code == 200


def shown(client, project, book="kern"):
    return next(b for b in client.get(project).json()["books"] if b["id"] == book)["abbr"]


def test_only_what_the_book_uses(client, project):
    term(client, project, 0, "SBOM", "Stückliste der Software", "Liste aller Bestandteile")
    term(client, project, 1, "TLS", "Transport Layer Security")
    term(client, project, 2, "API", "")
    term(client, project, 3, "", "Anmeldeseite")
    write(client, project, "kern-installation", "Die **SBOM**-Datei und die API.\n\n```\nTLS\n```\n\nSBOMX und xTLS zählen nicht.")
    assert shown(client, project) == [{"short": "SBOM", "long": "Stückliste der Software", "note": "Liste aller Bestandteile"}]
    write(client, project, "kern-installation", "Kurz.", tables=[{"rows": [[{"t": "Zwei TLSs"}]]}], rev=1)
    assert [a["short"] for a in shown(client, project)] == ["TLS"]


def test_readers_see_only_their_book(client, project, member):
    term(client, project, 0, "GEHEIM", "Nur in der vollständigen Dokumentation")
    write(client, project, "kern-installation", "GEHEIM")
    assert "GEHEIM" not in member("Lea", auditor=2).get(project).text


def test_release_keeps_its_abbreviations(client, project):
    write(client, project, "kern-installation", "Die SBOM.")
    first = release(client, project)
    assert "abbr" not in client.get(f"{project}/releases/{first}").json()["content"]
    term(client, project, 0, "SBOM", "Stückliste")
    second = release(client, project)
    found = client.get(f"{project}/releases/{second}").json()
    assert found["content"]["abbr"] == [{"short": "SBOM", "long": "Stückliste", "note": ""}]
    assert found["changes"]["abbr"] and not found["changes"]["list"]
    term(client, project, 0, "SBOM", "Anders")
    assert client.get(f"{project}/releases/{second}").json()["content"]["abbr"][0]["long"] == "Stückliste"


def test_older_database_gets_the_new_columns(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path / "alt"))
    (tmp_path / "alt").mkdir()
    old = sqlite3.connect(tmp_path / "alt" / "docsi.db")
    old.executescript("CREATE TABLE terms (project TEXT NOT NULL, id TEXT NOT NULL, word TEXT NOT NULL, avoid TEXT NOT NULL, PRIMARY KEY (project, id));"
                      "INSERT INTO terms VALUES ('p', 't', 'Wort', 'x');")
    old.close()
    with db.read() as c:
        assert dict(c.execute("SELECT * FROM terms").fetchone()) == {"project": "p", "id": "t", "word": "Wort", "avoid": "x", "short": "", "note": ""}


def test_tables_count_in_reading_order():
    grid = {"head": 0, "rows": [[{"t": "x"}]]}
    a, b, c = tables.norm({**grid, "caption": "A"}), tables.norm({**grid, "caption": "B"}), tables.norm(grid)
    book = {"title": "Buch", "chapters": [{"id": "a", "title": "A", "text": "[Tabelle 2]\n\nText", "tables": [a, b], "sections": [{"id": "b", "title": "B", "text": "", "tables": [c]}]}]}
    numbers = tables.numbers(book)
    assert [tables.label(t, numbers[id(t)]) for t in (a, b, c)] == ["Tabelle 2: A", "Tabelle 1: B", "Tabelle 3"]


def test_export_has_the_lists(tmp_path):
    drawing = "```mermaid\nflowchart LR\n    accTitle: Ablauf *eins*\n    a --> b\n```"
    assert figures.titles(drawing)[0][1] == "Ablauf *eins*"
    book = {"title": "Buch", "abbr": [{"short": "A_B", "long": "*Lang*", "note": "Erklärung"}], "chapters": [
        {"id": "a", "type": "task", "title": "A", "text": drawing, "tables": [tables.norm({"caption": "Ports [x]", "rows": [[{"t": "1"}]]})]}]}
    pages = build(sphinx_export.build_zip("T", book, "1", FRONT, None, None), tmp_path)
    page = pages["verzeichnisse.html"]
    assert all(x in page for x in ("Abbildung 1: Ablauf *eins*", "Tabelle 1: Ports [x]", "A_B", "*Lang*", "Erklärung", "kapitel/a.html"))
    assert "Tabelle 1: Ports [x]" in pages["kapitel/a.html"]
