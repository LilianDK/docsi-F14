"""Bücher übersetzen: je Absatz, nachvollziehbar und nie still überschrieben."""
import asyncio
import io
import json
import re
import zipfile

import pytest
from conftest import release, write

import database as db
import languages
import translate

PORT = "Die App lauscht auf Port 8000 und nimmt dort Anfragen aus dem Browser entgegen."
CODE = "```bash\nuvicorn main:app\n```"
BOOK = "books/kern/translations/en"
WORDS = {"Port": "port"}


def english(request):
    """Tut so, als würde übersetzt: setzt „EN “ vor den Text hinter dem Zeilenanfang."""
    text = request["messages"][-1]["content"]
    found = re.findall(r'<stueck nr="(\d+)">\n(.*?)\n</stueck>', text, re.S)
    make = lambda s: "\n".join(re.sub(r"^((?:#{1,6} |- |\d+\. |>\s*)?)(.*)$", lambda m: m[1] + ("EN " + m[2].replace("nicht", "not") if m[2] and "[!" not in m[2] else m[2]), line) for line in s.split("\n"))
    return "\n".join(f'<stueck nr="{n}">\n{make(s)}\n</stueck>' for n, s in found)


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(translate, "later", lambda _: None)


def work(project):
    asyncio.run(translate._work(project.split("/")[-1]))


def book(client, project):
    answer = client.get(f"{project}/{BOOK}/book")
    assert answer.status_code == 200, answer.text
    return answer.json()


def topic(client, project, topic="kern-installation"):
    return client.get(f"{project}/{BOOK}/topics/{topic}").json()


def find(tree, topic):
    return next(t for c in tree["chapters"] for t in [c, *c.get("sections", [])] if t["id"] == topic)


@pytest.fixture
def translated(client, project, fake_llm, quiet):
    fake_llm.answer = english
    text = f"{PORT}\n\n{CODE}\n\n- Erster Punkt\n- Zweiter Punkt mit `--port`\n\n[Tabelle 1]\n\n```bild\ndatei: {'a' * 32}\ntitel: Aufbau der App\nbeschreibung: Zwei Kästen\n```"
    table = {"caption": "Ports im Überblick", "head": 1, "rows": [[{"t": "Name"}, {"t": "Wert"}], [{"t": "APP_PORT"}, {"t": "8000"}], [{"t": "Zweck", "m": 1}, {"t": "Anfragen annehmen"}]]}
    assert write(client, project, "kern-installation", text, title="Aufsetzen", tables=[table]).status_code == 200
    assert client.post(f"{project}/{BOOK}").status_code == 200
    work(project)
    return project


def test_everything_readable_is_translated_and_code_stays(client, translated):
    found = book(client, translated)
    here = find(found, "kern-installation")
    assert here["title"] == "EN Aufsetzen" and found["title"].startswith("EN ")
    assert f"EN {PORT}" in here["text"] and CODE in here["text"] and "- EN Erster Punkt\n- EN Zweiter Punkt mit `--port`" in here["text"] and "[Tabelle 1]" in here["text"]
    assert "titel: EN Aufbau der App" in here["text"] and f"datei: {'a' * 32}" in here["text"]
    rows = here["tables"][0]["rows"]
    assert here["tables"][0]["caption"] == "EN Ports im Überblick" and rows[1][0]["t"] == "APP_PORT" and rows[1][1]["t"] == "8000" and rows[2][0]["t"] == "Zweck" and rows[2][1]["t"] == "EN Anfragen annehmen"
    now = client.get(f"{translated}/{BOOK}").json()
    assert now["done"] == now["total"] and now["checked"] == 0 and not now["failed"]
    assert client.get(translated).json()["books"][0]["languages"]["en"]["done"] == now["total"]


def test_only_the_changed_paragraph_is_translated_again_with_the_old_one_as_model(client, translated, fake_llm):
    mine = next(p for p in topic(client, translated) if p["source"] == PORT)
    assert client.put(f"{translated}/{BOOK}/texts/{mine['key']}", json={"text": "The app listens on port 8000."}).status_code == 200
    assert next(p for p in topic(client, translated) if p["source"] == PORT)["status"] == "checked"
    old = find(client.get(translated).json()["books"][0], "kern-installation")
    now = client.get(translated).json()["edits"]["kern-installation"]
    write(client, translated, "kern-installation", now["text"].replace("8000", "9000"), rev=now["rev"], title=now["title"], tables=now["tables"])
    fake_llm.requests.clear()
    work(translated)
    assert not fake_llm.requests   # der Abschnitt ruht noch nicht
    client.post(f"{translated}/{BOOK}")
    work(translated)
    assert len(fake_llm.requests) == 1 and "The app listens on port 8000." in fake_llm.requests[0]["messages"][-1]["content"]
    new = next(p for p in topic(client, translated) if p["source"] == PORT.replace("8000", "9000"))
    assert new["status"] == "machine" and new["old"]["text"] == "The app listens on port 8000."
    assert client.get(translated).json()["books"][0]["languages"]["en"]["changed"] == 1 and old
    # zurückgenommen: Die geprüfte Übersetzung gilt wieder
    write(client, translated, "kern-installation", now["text"], rev=now["rev"] + 1, title=now["title"], tables=now["tables"])
    assert "The app listens on port 8000." in find(book(client, translated), "kern-installation")["text"]


def test_confirming_counts_only_what_was_seen(client, translated):
    seen = {p["key"]: p["text"] for p in topic(client, translated)}
    first = next(iter(seen))
    client.post(f"{translated}/{BOOK}/checked", json={"texts": {**seen, first: "etwas anderes"}})
    assert {p["key"]: p["status"] for p in topic(client, translated)} == {k: "machine" if k == first else "checked" for k in seen}


@pytest.mark.parametrize("source, text, gone", [
    ("Der Port ist `8000`.", "The port is 8000.", ["`8000`"]), ("Es sind 1.000,5 Zeilen.", "There are 1,000.5 lines.", []), ("Höchstens 20 Dateien.", "At most twenty files.", ["20"]),
    ("Das ist nicht erlaubt.", "That is allowed.", ["nicht"]), ("Das ist nicht erlaubt.", "That is not allowed.", []), ("Ohne Netz geht es auch.", "It is unavailable offline.", []),
    ("Siehe [Ziel](#kern-faq).", "See [target](#kern-faq).", []), ("Siehe [Ziel](#kern-faq).", "See target.", ["#kern-faq"])])
def test_numbers_code_links_and_negation_are_compared(source, text, gone):
    assert translate.problems(source, text) == gone


def test_a_broken_answer_never_reaches_the_book(client, project, fake_llm, quiet):
    write(client, project, "kern-installation", "- Eins von zwei\n- Zwei von zwei")
    fake_llm.answer = lambda r: '<stueck nr="1">\nSee [here](https://example.org)\n</stueck>'
    client.post(f"{project}/{BOOK}")
    work(project)
    assert "- Eins von zwei\n- Zwei von zwei" in find(book(client, project), "kern-installation")["text"]
    assert client.get(f"{project}/{BOOK}").json()["failed"] > 0


def test_without_ai_the_order_stays_and_says_why(client, project, fake_llm, quiet):
    fake_llm.status = 500
    client.post(f"{project}/{BOOK}")
    work(project)
    now = client.get(f"{project}/{BOOK}").json()
    assert now["problem"] and now["done"] == 0 and not now["failed"]
    fake_llm.status, fake_llm.answer = 200, english
    work(project)
    now = client.get(f"{project}/{BOOK}").json()
    assert now["done"] == now["total"] and not now["problem"]
    client.delete(f"{project}/{BOOK}")
    assert client.get(f"{project}/{BOOK}").json()["paused"]


def test_names_from_the_concept_model_are_fixed(client, translated):
    with db.write() as c:
        c.execute("INSERT INTO concepts (project, sort, id, data, confirmed, at) VALUES (?, 'concept', 'x', ?, 1, '')",
                  (translated.split("/")[-1], json.dumps({"texts": {"de": {"name": "Anfragen annehmen"}, "en": {"name": "accept requests"}}})))
        assert translate._names(c, translated.split("/")[-1], "en") == {"Anfragen annehmen": "accept requests"}


def test_release_freezes_the_translation(client, translated):
    points = client.get(f"{translated}/books/kern/check").json()["points"]
    assert next(p for p in points if p["kind"] == "translation")["missing"] == 0
    first = release(client, translated)
    found = client.get(f"{translated}/releases/{first}").json()["translations"]["en"]
    assert found["done"] == found["total"] and found["changes"] is None and find(found["content"], "kern-installation")["title"] == "EN Aufsetzen"
    assert client.post(f"{translated}/books/kern/releases", json={"why": "x"}).status_code == 409   # nichts geändert
    mine = next(p for p in topic(client, translated) if p["source"] == PORT)
    client.put(f"{translated}/{BOOK}/texts/{mine['key']}", json={"text": "The app listens on port 8000."})
    second = release(client, translated)   # nur die Übersetzung ist anders
    newer = client.get(f"{translated}/releases/{second}").json()
    assert newer["changes"]["list"] == [] and [t["id"] for t in newer["translations"]["en"]["changes"]["list"]] == ["kern-installation"]
    assert f"EN {PORT}" in find(client.get(f"{translated}/releases/{first}").json()["translations"]["en"]["content"], "kern-installation")["text"]


def test_export_speaks_the_language(client, translated):
    release_id = release(client, translated)
    answer = client.get(f"{translated}/books/kern/export", params={"release": release_id, "language": "en"})
    archive = zipfile.ZipFile(io.BytesIO(answer.content))
    assert "language = 'en'" in archive.read("conf.py").decode()
    page = archive.read("kapitel/kern-installation.md").decode()
    assert "EN Aufsetzen" in page and "Table 1" in page and "Tabelle" not in page
    assert archive.read("verzeichnisse.md").decode().startswith("# Indexes") and "Status: Release 1" in archive.read("index.md").decode()
    assert client.get(f"{translated}/books/kern/export", params={"release": release_id, "language": "fr"}).status_code == 404
    assert languages.say("Tabelle") == "Tabelle"


def test_rights(client, translated, member):
    reader, releases = member("Leserin", kern=2), member("Nur Releases", kern=1)
    assert reader.get(f"{translated}/{BOOK}/book").status_code == 200 and releases.get(f"{translated}/{BOOK}/book").status_code == 404
    for call in (reader.get(f"{translated}/{BOOK}"), reader.post(f"{translated}/{BOOK}"), reader.get(f"{translated}/{BOOK}/topics/kern-installation"), reader.delete(f"{translated}/{BOOK}")):
        assert call.status_code == 404
    assert client.post(f"{translated}/books/kern/translations/fr").status_code == 404
