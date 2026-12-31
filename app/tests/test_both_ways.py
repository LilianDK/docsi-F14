"""Deutsch und Englisch gleichwertig: Änderungen am Englischen gehen ins Original, Kommentare stehen in beiden Sprachen, die Herkunft steht dabei."""
import asyncio

import pytest
from conftest import write
from test_translate import BOOK, PORT, english, find, quiet, topic, translated, work  # noqa: F401

import both_ways

ENGLISH = "The app listens on port 9000 and is not open to the internet."
GERMAN = "Die App lauscht auf Port 9000 und ist nicht aus dem Internet erreichbar."


def german(request):
    """Antwortet auf den Weg zurück mit GERMAN, sonst wie bisher."""
    return f'<stueck nr="1">\n{GERMAN}\n</stueck>' if "aus dem Englischen" in request["messages"][0]["content"] else english(request)


def piece(client, project, source):
    return next((p for p in topic(client, project) if p["source"] == source), None)


def save(client, project, key, text=ENGLISH, both=True):
    return client.put(f"{project}/{BOOK}/texts/{key}", json={"text": text, "both": both})


def test_a_change_of_the_english_text_goes_into_the_original_and_not_back(client, translated, fake_llm):  # noqa: F811
    mine = piece(client, translated, PORT)
    assert mine["back"]
    assert save(client, translated, mine["key"]).status_code == 200
    assert piece(client, translated, PORT)["rewrite"] == "waiting"
    fake_llm.answer, fake_llm.requests[:] = german, []
    work(translated)
    now = client.get(translated).json()["edits"]["kern-installation"]
    assert GERMAN in now["text"] and PORT not in now["text"] and "```bild" in now["text"]
    new = piece(client, translated, GERMAN)
    assert (new["text"], new["status"], new["rewrite"], new["old"]["source"]) == (ENGLISH, "checked", "", PORT)
    assert f"EN {PORT}" in fake_llm.requests[0]["messages"][-1]["content"] and PORT in fake_llm.requests[0]["messages"][-1]["content"]   # die KI kennt beide früheren Fassungen
    client.post(f"{translated}/{BOOK}")
    work(translated)
    assert len(fake_llm.requests) == 1   # eine Übersetzung löst keine weitere aus
    line = client.get(f"{translated}/{BOOK}/topics/kern-installation/log").json()[0]
    assert (line["source"], line["target"], line["original"], line["text"], line["who"], line["prompt"]) == ("en", "de", ENGLISH, GERMAN, "Chefin", both_ways.VERSION) and line["model"] and line["at"]
    # im Deutschen zurückgenommen: Dazu gehört wieder die frühere englische Fassung
    write(client, translated, "kern-installation", now["text"].replace(GERMAN, PORT), rev=now["rev"], title=now["title"], tables=now["tables"])
    assert piece(client, translated, PORT)["text"] == f"EN {PORT}"


def test_only_the_english_text_can_change_as_well(client, translated, fake_llm):  # noqa: F811
    mine = piece(client, translated, PORT)
    save(client, translated, mine["key"], both=False)
    work(translated)
    assert piece(client, translated, PORT)["text"] == ENGLISH
    line = client.get(f"{translated}/{BOOK}/topics/kern-installation/log").json()[0]
    assert (line["source"], line["model"], line["who"]) == ("de", "", "Chefin")


@pytest.mark.parametrize("answer", ["Die App lauscht auf einem Port und ist nicht erreichbar.", "Die App lauscht auf Port 9000 und ist aus dem Internet erreichbar.", "- Port 9000 nicht"])
def test_a_wrong_answer_never_changes_the_original(client, translated, fake_llm, answer):  # noqa: F811
    before = client.get(translated).json()["edits"]["kern-installation"]
    mine = piece(client, translated, PORT)
    save(client, translated, mine["key"])
    fake_llm.answer = f'<stueck nr="1">\n{answer}\n</stueck>'
    work(translated)
    assert client.get(translated).json()["edits"]["kern-installation"] == before
    assert piece(client, translated, PORT)["rewrite"] == "failed"
    fake_llm.answer = german   # noch einmal gespeichert
    save(client, translated, mine["key"])
    work(translated)
    assert piece(client, translated, GERMAN)


def test_without_ai_the_change_waits(client, translated, fake_llm):  # noqa: F811
    save(client, translated, piece(client, translated, PORT)["key"])
    fake_llm.status = 500
    work(translated)
    assert piece(client, translated, PORT)["rewrite"] == "waiting" and translated.split("/")[-1] in both_ways.waiting()
    fake_llm.status, fake_llm.answer = 200, german
    work(translated)
    assert piece(client, translated, GERMAN)


def test_headings_of_the_template_stay(client, translated):  # noqa: F811
    other = next(p for p in topic(client, translated, "kern-logging"))
    assert not other["back"] and save(client, translated, other["key"]).status_code == 409


def test_rights_of_the_log_and_the_way_back(client, translated, member):  # noqa: F811
    reader, key = member("Leserin", kern=2), piece(client, translated, PORT)["key"]
    assert reader.get(f"{translated}/{BOOK}/topics/kern-installation/log").status_code == 404
    assert save(reader, translated, key).status_code == 404


# ---------- Kommentare ----------
def comment(client, project, text, n="a", **more):
    assert client.post(f"{project}/comments", json={"id": n * 32, "topic": "kern-installation", "text": text, **more}).status_code == 200


def comments(client, project):
    return client.get(project).json()["comments"]


def test_comments_in_both_languages(client, project, fake_llm):
    fake_llm.answer = english
    comment(client, project, "Bitte den Port noch einmal prüfen")
    comment(client, project, "Please check this again", "b", language="en")
    comment(client, project, "ok danke", "c")
    assert comments(client, project)["a" * 32]["translated"]["status"] == "waiting"
    asyncio.run(both_ways._comments())
    found = comments(client, project)
    assert found["a" * 32]["text"] == "Bitte den Port noch einmal prüfen" and found["a" * 32]["translated"]["text"] == "EN Bitte den Port noch einmal prüfen"
    assert found["b" * 32]["language"] == "en" and found["b" * 32]["translated"]["model"] and found["b" * 32]["translated"]["prompt"] == both_ways.VERSION
    assert found["c" * 32]["translated"]["status"] == "same" and len(fake_llm.requests) == 2
    assert "aus dem Englischen ins Deutsche" in fake_llm.requests[1]["messages"][0]["content"]
    asyncio.run(both_ways._comments())
    assert len(fake_llm.requests) == 2
    client.delete(f"{project}/comments/{'a' * 32}")
    assert "a" * 32 not in comments(client, project)


def test_comments_wait_without_ai(client, project, fake_llm):
    fake_llm.status = 500
    comment(client, project, "Bitte den Port noch einmal prüfen")
    asyncio.run(both_ways._comments())
    assert comments(client, project)["a" * 32]["translated"]["status"] == "waiting"
    assert client.post(f"{project}/comments", json={"id": "d" * 32, "topic": "kern-installation", "text": "x", "language": "fr"}).status_code == 422
