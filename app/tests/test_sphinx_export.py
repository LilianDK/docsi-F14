"""Das exportierte Projekt wird wirklich mit Sphinx gebaut, Warnungen gelten als Fehler."""
import io
import random
import subprocess
import sys
import zipfile

import inventory
import sphinx_export
import tables
from conftest import SOURCE, release, write

FRONT = {"title": 'Shop "\'\\ *neu*', "subtitle": "Untertitel", "text": "Eins\n\nZwei", "rows": [("Stand", "Release 1"), ("Organisation", "A_B")], "picture": None}


def build(data: bytes, folder) -> dict[str, str]:
    zipfile.ZipFile(io.BytesIO(data)).extractall(folder / "docs")
    run = subprocess.run([sys.executable, "-m", "sphinx", "-W", "--keep-going", "-b", "html", str(folder / "docs"), str(folder / "html")],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert run.returncode == 0, run.stderr[-3000:]
    return {p.relative_to(folder / "html").as_posix(): p.read_text(encoding="utf-8") for p in (folder / "html").rglob("*.html")}


def test_export_builds_and_includes_no_files(tmp_path):
    secret = tmp_path / "geheim.txt"
    secret.write_text("STRENG-GEHEIM")
    source = SOURCE + f'\n\ndef trick():\n    """```\n    ```{{include}} {secret.as_posix()}\n    ```\n    """\n'
    found = inventory.build({"shop/__init__.py": b"", "shop/cart.py": source.encode()})
    text = f"## Start\n\n```{{include}} {secret.as_posix()}\n```\n\n~~~ {{literalinclude}} {secret.as_posix()}\n~~~\n\n[weg](#gibt-es-nicht) [da](#b)"
    table = {"head": 1, "rows": [[{"t": f"```\n.. include:: {secret.as_posix()}"}], [{"t": f":raw:`x` |{secret.as_posix()}|\n```{{include}} {secret.as_posix()}"}]]}
    book = {"title": "Buch", "chapters": [
        {"id": "a", "type": "task", "title": "Kapitel *a*", "text": text, "tables": [tables.norm(table)], "sections": [
            {"id": "b", "type": "concept", "title": "Abschnitt", "text": ""}]}]}
    pages = build(sphinx_export.build_zip("Shop", book, "Release 1", FRONT, None, found), tmp_path)
    assert "Warenkorb" in pages["referenz/shop.cart.html"] and "Untertitel" in pages["index.html"]
    assert not any("STRENG-GEHEIM" in html for html in pages.values())


def test_any_table_builds(tmp_path):
    """Zufällige Tabellen mit Verbindungen, Sonderzeichen, Links und breiten Zeichen."""
    dice = random.Random(14)
    words = ["", "Feld", "a|b", "*x*", "`c`", "``", "_", "x_", "|x|", "- eins", "1. zwei", "::", ".. note::", "漢字", "Zeile\nzwei\n- drei", "\\", "+---+",
             "[Ziel](#a)", "[weg](#x)", "[Netz](https://example.org/a_b?c=*)", "ä" * 30, "a\u0301", "=====", ":ref:`a`", "[1]_", "<b>"]
    many = []
    for _ in range(60):
        rows, cols = dice.randint(1, 5), dice.randint(1, 5)
        many.append(tables.norm({"caption": dice.choice(words), "head": dice.randint(0, 3), "widths": dice.choice([[], [100 / cols] * cols]), "rows": [[
            {"t": dice.choice(words), "c": dice.choice([1, 1, 1, 2, 3]), "r": dice.choice([1, 1, 1, 2]), "b": dice.random() < .2, "m": dice.random() < .2}
            for _ in range(cols)] for _ in range(rows)]}))
    book = {"title": "Buch", "chapters": [{"id": "a", "type": "reference", "title": "A", "text": "[Tabelle 3]", "tables": many}]}
    pages = build(sphinx_export.build_zip("T", book, "1", FRONT, None, None), tmp_path)
    assert pages["kapitel/a.html"].count("<table") == 60
    expected = sum(1 for t in many for r in t["rows"] for c in r if c)
    assert pages["kapitel/a.html"].count("<td") + pages["kapitel/a.html"].count("<th ") + pages["kapitel/a.html"].count("<th>") == expected


def test_real_release_with_changes_and_cover(client, project, tmp_path):
    write(client, project, "kern-installation", "Alter Text zum Installieren der App", tables=[{"head": 1, "rows": [[{"t": "Port"}], [{"t": "80"}]]}])
    release(client, project)
    write(client, project, "kern-installation", "Neuer Text zum Installieren der App", rev=1, title="Einrichtung")
    client.put(f"{project}/books/kern/cover", json={"settings": {"title": "Handbuch", "level": "Intern"}, "rev": 0})
    second = release(client, project)
    data = client.get(f"{project}/books/kern/export?release={second}&reference=true").content
    pages = build(data, tmp_path)
    assert "deckblatt.jpg" in zipfile.ZipFile(io.BytesIO(data)).namelist()
    assert "Handbuch" in pages["index.html"] and "Intern" in pages["index.html"] and "Auditor" not in pages["index.html"]
    assert "[neu: Neuer]" in pages["aenderungen.html"] and "Hieß vorher" in pages["aenderungen.html"]


def test_diagrams_stay_readable_as_text():
    """Ohne Erweiterung kennt Sphinx kein Mermaid, der Quelltext bleibt als Codeblock stehen."""
    from sphinx_export import safe_markdown
    assert safe_markdown("```mermaid\nflowchart LR\n```") == "```text\nflowchart LR\n```"
