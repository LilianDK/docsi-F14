"""Formatierter Text: Schreibweise lesen, für Suche und Vergleich weglassen, nach Sphinx übersetzen."""
import random

import marks
import paragraphs
import sphinx_export
from conftest import release, write
from test_sphinx_export import FRONT, build


def test_marks_are_read_and_dropped():
    text = "**fett *beides***, ~~weg~~, `a*b`, [bunt]{rot auf-grau u}, [Link](#kern-x), \\*kein\\*, 2 * 3 * 4, a*b*c, [x]{lila}"
    assert marks.bare(text) == "fett beides, weg, a*b, bunt, [Link](#kern-x), *kein*, 2 * 3 * 4, a*b*c, [x]{lila}"
    assert [p for p in marks.pieces(text) if p.get("c")] == [{"t": "bunt", "u": 1, "c": "rot", "g": "grau"}]
    assert marks.bare("> [!TIPP]\n> Das *hilft*.\n\n\\- keine Liste\n```\n**roh**\n```") == "Tipp:\nDas hilft.\n\n- keine Liste\n```\n**roh**\n```"
    assert paragraphs.readable("- Ein [**roter**]{rot} Punkt") == "Ein roter Punkt"


def test_only_new_format_is_said_in_the_release(client, project):
    write(client, project, "kern-installation", "Das Archiv zuerst entpacken.")
    release(client, project)
    write(client, project, "kern-installation", "Das Archiv **zuerst** [entpacken]{rot}.", rev=1)
    second = client.get(f"{project}/releases/{release(client, project)}").json()["changes"]["list"]
    assert [e["lines"] for e in second] == [[[{"op": "", "t": "Nur die Formatierung wurde geändert."}]]]
    write(client, project, "kern-installation", "Das Archiv **danach** [entpacken]{rot}.", rev=2)
    third = client.get(f"{project}/releases/{release(client, project)}").json()["changes"]["list"]
    assert third[0]["lines"] == [[{"op": "", "t": "Das Archiv "}, {"op": "del", "t": "zuerst"}, {"op": "ins", "t": "danach"}, {"op": "", "t": " entpacken."}]]


def test_formatted_text_builds(tmp_path):
    secret = tmp_path / "geheim.txt"
    secret.write_text("STRENG-GEHEIM")
    fixed = ("Ein **fettes** und [**rotes**]{rot} Wort, ~~weg~~.\n\n> [!ACHTUNG]\n> Vorsicht *hier*.\n> ```{include} " + secret.as_posix() +
             "\n> ```\n\n\\- keine Liste\n\n```python\n**roh**\n```")
    chance = random.Random(7)
    parts = ["Wort", " ", "*", "**", "~~", "`", "[", "]", "]{rot}", "]{u auf-gruen}", "\\", "{", "}", "<b>", "$", "- ", "> ", "> [!TIPP]\n> ", "\n", "\n\n", ":", "|", "_", "1. ", "```"]
    wild = ["".join(chance.choice(parts) for _ in range(40)) for _ in range(60)]
    book = {"title": "Buch", "chapters": [
        {"id": "a", "type": "concept", "title": "Fest", "text": fixed, "sections": []},
        *({"id": f"w{i}", "type": "concept", "title": "Zufall", "text": t, "sections": []} for i, t in enumerate(wild))]}
    pages = build(sphinx_export.build_zip("Shop", book, "Release 1", FRONT, None, None), tmp_path)
    page = pages["kapitel/a.html"]
    assert '<span class="ink-rot"><strong>rotes</strong></span>' in page and 'class="admonition warning"' in page and '<span class="durch">weg</span>' in page
    assert not any("STRENG-GEHEIM" in html for html in pages.values())
