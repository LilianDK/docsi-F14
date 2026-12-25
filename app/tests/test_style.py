"""Klare Sprache: Zählregeln, Wortliste, Umformulieren."""
import pytest
import style

TERMS = [{"word": "Anmeldeseite", "avoid": ["Login-Maske", "Login"]}]


def found(text, kind="task"):
    return style.notes(text, kind, TERMS)


@pytest.mark.parametrize("text", [
    "Wenn Sie fertig sind, klicken Sie auf Speichern.",
    "Halten Sie die Taste gedrückt und klicken Sie auf OK.",
    "Prüfen Sie, ob die Datei gespeichert wird.",
    "Die Datenbank wird automatisch gesichert.",
    "Der Dienst wird die Datei angeben.",
    "Sie können die Datei öffnen, dann können Sie sie ändern.",
    "1. `start` ausführen\n2. Ergebnis prüfen",
    "Python 3.12 is required.",
    "Die Anmeldeseite öffnet `login.html`. Rufen Sie sie z. B. am 24. Dezember auf.",
    "| Eins | Zwei |\n|---|---|\n| " + "Wort " * 40 + "|",
    "Führen Sie `" + "lang " * 30 + "` aus.",
])
def test_good_text_stays_quiet(text):
    assert found(text) == []


@pytest.mark.parametrize("text, hint", [
    ("Öffnen Sie die Datei und klicken Sie auf Speichern.", "zwei Anweisungen"),
    ("Datei öffnen und dann den Dienst starten.", "zwei Anweisungen"),
    ("Das Papierfach wird wieder befüllt.", "wer handelt"),
    ("The service must be restarted.", "wer handelt"),
    ("Öffnen Sie die Login-Maske.", "„Anmeldeseite“"),
    ("- kurz\n- " + "Wort " * 25, "25 Wörter"),
])
def test_unclear_text_gets_a_hint(text, hint):
    assert len(found(text)) == 1 and hint in found(text)[0]


def test_type_decides():
    words = "Wort " * 25
    assert found(words) and not found(words, "concept")
    assert not found("Die Datei wird gespeichert.", "concept")
    assert "7 Sätze" in found("Das ist kurz. " * 7, "concept")[0]


def test_lost_facts_are_named():
    own = "Achtung: Port 8443 nie öffnen, siehe [Backup](#kern-backup), PostgreSQL und `sync.sh`."
    assert style.lost(own, own) == []
    assert set(style.lost(own, "Port öffnen.")) == {"8443", "PostgreSQL", "sync.sh", "Backup", "Achtung"}


def hints(client, project, text, topic="kern-installation"):
    return [h for h in client.post(f"{project}/topics/{topic}/hints", json={"text": text}).json()["hints"] if h["kind"] == "style"]


TERM = "a" * 32
WRONG = "Öffnen Sie die Login-Maske auf Port 8443."


def test_word_list_and_hiding(client, project):
    assert hints(client, project, WRONG) == []
    client.put(f"{project}/terms/{TERM}", json={"word": " Anmeldeseite ", "avoid": ["Login-Maske", "", "Login-Maske"]})
    assert client.get(project).json()["terms"] == {TERM: {"word": "Anmeldeseite", "avoid": ["Login-Maske"], "short": "", "note": ""}}
    [hint] = hints(client, project, WRONG)
    assert hint["own"] == WRONG and "Anmeldeseite" in hint["notes"][0]
    client.put(f"{project}/topics/kern-installation/hidden-hints/{hint['key']}")
    assert hints(client, project, WRONG) == []
    client.delete(f"{project}/terms/{TERM}")
    assert client.get(project).json()["terms"] == {}


def test_word_list_rights(client, project, member):
    reader, writer = member("Lea", kern=2), member("Ben", auditor=3)
    body = {"word": "Anmeldeseite", "avoid": []}
    assert reader.put(f"{project}/terms/{TERM}", json=body).status_code == 404
    assert reader.get(project).json()["terms"] is None
    assert writer.put(f"{project}/terms/{TERM}", json=body).status_code == 200
    assert reader.delete(f"{project}/terms/{TERM}").status_code == 404
    assert client.get(project).json()["terms"]


def test_rephrase(client, project, fake_llm, member):
    client.put(f"{project}/terms/{TERM}", json={"word": "Anmeldeseite", "avoid": ["Login-Maske"]})
    fake_llm.answer = "<absatz>\nÖffnen Sie die [Anmeldeseite](#kern-backup).\n</absatz>"
    answer = client.post(f"{project}/topics/kern-installation/rephrase", json={"own": WRONG}).json()
    assert answer == {"text": "Öffnen Sie die Anmeldeseite.", "lost": ["8443"]}   # erfundene Links fallen weg
    system, user = (m["content"] for m in fake_llm.requests[-1]["messages"])
    assert "höchstens 20 Wörter" in system and "„Anmeldeseite“, nicht: Login-Maske" in system and WRONG in user
    reader = member("Lea", kern=2)
    assert reader.post(f"{project}/topics/kern-installation/rephrase", json={"own": WRONG}).status_code == 404


def test_drafts_follow_the_same_rules(client, project, fake_llm):
    client.put(f"{project}/terms/{TERM}", json={"word": "Anmeldeseite", "avoid": ["Login-Maske"]})
    client.post(f"{project}/topics/kern-installation/draft")
    system = fake_llm.requests[-1]["messages"][0]["content"]
    assert "höchstens 20 Wörter" in system and "Login-Maske" in system
