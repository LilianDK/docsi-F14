"""Prüfung vor dem Release: was sie findet, wie sich Punkte lösen lassen und was am Release steht."""
import json
import math
import random

import pytest

import paragraphs
import similar
from check import _expired, _near_meaning, _pairs

BACKUP = "Das Backup läuft jede Nacht um 2 Uhr und sichert die Datenbank sowie alle hochgeladenen Dateien."
AGAIN = "Das Backup läuft jede Nacht um 4 Uhr und sichert die Datenbank sowie alle hochgeladenen Dateien."
BOOK = "auditor"


@pytest.fixture
def book(client, project):
    """(prüfen, schreiben) für das Buch des Auditors, zwei seiner Abschnitte."""
    topics = [t["id"] for b in client.get(project).json()["books"] if b["id"] == BOOK for c in b["chapters"] for t in [c, *c.get("sections", [])]]

    def write(n, text, rev=0):
        answer = client.put(f"{project}/topics/{topics[n]}", json={"title": "", "text": text, "tables": [], "rev": rev})
        assert answer.status_code == 200, answer.text

    def look():
        answer = client.get(f"{project}/books/{BOOK}/check")
        assert answer.status_code == 200, answer.text
        return answer.json()
    return look, write, topics


def test_finds_what_can_be_measured(client, project, book):
    look, write, topics = book
    assert look()["points"] == []
    client.put(f"{project}/terms/{'a' * 32}", json={"word": "Warenkorb", "avoid": ["Einkaufswagen"]})
    write(0, "Der [Ablauf](#gibt-es-nicht) ist neu.\n\nOffen: Wer prüft das?\n\nIm Einkaufswagen liegt Ware.\n\n[Weiter](https://example.org)")
    client.post(f"{project}/comments", json={"id": "c" * 32, "topic": topics[0], "text": "Stimmt das?"})
    found = look()
    kinds = {p["kind"]: p for p in found["points"]}
    assert set(kinds) >= {"link", "open", "word"} and kinds["link"]["label"] == "Ablauf" and kinds["word"]["right"] == "Warenkorb"
    assert kinds["open"]["text"] == "Offen: Wer prüft das?"
    assert topics[1] in {t["id"] for t in found["hints"]["empty"]} and found["meaning"] == "off"


def test_pairs_are_judged_once_and_only_for_this_wording(client, project, book, fake_llm):
    look, write, topics = book
    write(0, BACKUP)
    write(1, AGAIN)
    pair = look()["points"][0]
    assert pair["kind"] == "similar" and (pair["a"]["id"], pair["b"]["id"]) == (topics[0], topics[1])
    fake_llm.answer = json.dumps({"urteil": "widerspruch", "grund": "Die Uhrzeit ist verschieden.", "vorschlag": "Es gilt 2 Uhr."})
    said = client.post(f"{project}/books/{BOOK}/check/{pair['key']}/verdict").json()
    assert said["verdict"] == "conflict" and said["text"] == ""   # was stimmt, rät die KI nicht
    assert look()["points"][0]["kind"] == "conflict" and len(fake_llm.requests) == 1
    # Neuer Wortlaut, neuer Punkt
    write(1, AGAIN + " Danach prüft es sie.", rev=1)
    assert look()["points"][0]["kind"] == "similar"
    assert client.post(f"{project}/books/{BOOK}/check/{pair['key']}/verdict").status_code == 404
    fake_llm.answer = json.dumps({"urteil": "verwandt", "grund": "Zwei Läufe."})
    client.post(f"{project}/books/{BOOK}/check/{look()['points'][0]['key']}/verdict")
    assert look()["points"] == []


def test_release_needs_a_reason_and_keeps_it(client, project, book, member):
    look, write, topics = book
    write(0, BACKUP)
    write(1, AGAIN + "\n\nOffen: Geheimer Name fehlt.")
    url = f"{project}/books/{BOOK}"
    assert client.post(f"{url}/releases", json={}).status_code == 409
    pair = next(p for p in look()["points"] if "a" in p)
    assert client.put(f"{url}/check/{pair['key']}", json={"reason": "Zwei Systeme."}).status_code == 200
    assert next(p for p in look()["points"] if "a" in p)["reason"] == "Zwei Systeme."
    assert client.post(f"{url}/releases", json={}).status_code == 409   # der zweite Punkt ist noch offen
    release = client.post(f"{url}/releases", json={"why": "Kommt später."}).json()["id"]
    kept = client.get(f"{project}/releases/{release}").json()
    assert [(p["kind"], p["reason"]) for p in kept["points"]] == [("similar", "Zwei Systeme."), ("open", "Kommt später.")]
    assert "Geheimer" not in json.dumps(kept["points"])
    # Wer nur Releases liest, sieht die internen Punkte nicht und darf nicht prüfen
    reader = member("Rita", **{BOOK: 1})
    assert reader.get(f"{project}/releases/{release}").json()["points"] == []
    assert reader.get(f"{url}/check").status_code in (403, 404)
    commenter = member("Kim", **{BOOK: 2})
    assert commenter.get(f"{url}/check").status_code == 200
    assert commenter.put(f"{url}/check/{pair['key']}", json={"reason": "x"}).status_code in (403, 404)


def test_expired_support():
    assert _expired("Support von 01.01.2019 bis 31.12.2020.") == "31.12.2020"
    assert _expired("Bis 2020-12-31, verlängert bis 31.12.2999.") == "" == _expired("Bis 45.13.2020, sonst nichts.")


def test_no_pair_is_missed():
    """Der schnelle Weg findet dieselben Paare wie jeder gegen jeden."""
    words = "Backup Nacht Datenbank Dateien sichert prüft Server Konto Rechnung Kunde Export Import Fehler Bericht".split()
    texts = [" ".join(words[(i * 7 + j * (i % 5 + 1)) % 14] for j in range(6 + i % 6)) + f" läuft Punkt{i % 9} täglich weiter." for i in range(160)]
    topics = [{"id": f"t{i}", "nr": str(i), "title": "T", "text": t} for i, t in enumerate(texts)]
    read = [paragraphs.comparable(t)[0][1] for t in texts]
    slow = {(f"t{i}", f"t{j}") for j in range(160) for i in range(j) if similar.same_words(read[i], read[j]) >= similar.SAME_WORDS and not similar.parallel(read[i], read[j])}
    assert slow and {(p["a"]["id"], p["b"]["id"]) for p in _pairs(topics)} == slow


def test_meaning_finds_what_the_vectors_say():
    dice = random.Random(4)
    unit = lambda v: [x / math.hypot(*v) for x in v]   # noqa: E731
    base = [unit([dice.gauss(0, 1) for _ in range(512)]) for _ in range(12)]
    rows = [unit([x + dice.gauss(0, .001 + n % 5 * .012) for x in base[n % 12]]) for n in range(60)]
    all_ = [({}, "", f"Absatz {n}") for n in range(60)]
    near = {paragraphs.key(f"Absatz {n}"): v for n, v in enumerate(rows)}
    slow = {(m, n) for n in range(60) for m in range(n) if math.sumprod(rows[m], rows[n]) >= .7}
    assert slow and set(_near_meaning(all_, near, .7)) == slow
