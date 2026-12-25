"""Schreibhilfe: Doppeltes finden, Links vorschlagen, Rechte."""
import asyncio
import json
import sqlite3
import zlib

import httpx
import pytest
from conftest import write

import config
import llm
import similar
import vectors

BACKUP = "Das Backup läuft jede Nacht um 2 Uhr und sichert die Datenbank sowie alle hochgeladenen Dateien."
AGAIN = "Jede Nacht um 2 Uhr werden die Datenbank und alle hochgeladenen Dateien gesichert."
OTHER = "Der gesamte Bestand wandert täglich in den frühen Morgenstunden auf ein zweites System."   # dasselbe in ganz anderen Worten


def ask(client, project, text, topic="kern-installation"):
    response = client.post(f"{project}/topics/{topic}/hints", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def test_words_separate_the_examples():
    score = {k: [similar.same_words(a, b) for a, b in pairs] for k, pairs in vectors.EXAMPLES.items()}
    assert max(score["verwandt"]) < similar.SAME_WORDS - .08
    assert sum(s >= similar.SAME_WORDS for s in score["doppelt"]) >= len(score["doppelt"]) - 1
    assert not any(similar.parallel(a, b) for a, b in vectors.EXAMPLES["doppelt"])


def test_same_sentence_about_something_else_is_not_double():
    assert similar.parallel("Das Feld Kundennummer ist ein Pflichtfeld und hat höchstens zehn Zeichen.",
                            "Das Feld Rechnungsnummer ist ein Pflichtfeld und hat höchstens zehn Zeichen.")
    # Eine veraltete Kopie mit anderer Zahl soll auffallen
    assert not similar.parallel(BACKUP, BACKUP.replace("2 Uhr", "3 Uhr"))


def test_double_is_found_in_the_same_book_only(client, project):
    write(client, project, "kern-backup", BACKUP)
    write(client, project, "auditor-anleitungen", AGAIN)
    found = ask(client, project, f"Vorher lesen.\n\n{AGAIN}")["hints"]
    assert [(h["kind"], h["id"], h["nr"], h["own"], h["other"]) for h in found] == [("double", "kern-backup", "6.3", AGAIN, BACKUP)]
    assert ask(client, project, AGAIN, "auditor-faq")["hints"][0]["id"] == "auditor-anleitungen"
    assert ask(client, project, f"```\n{AGAIN}\n```\n\n## {AGAIN}")["hints"] == []   # Code und Überschriften zählen nicht


def test_double_inside_one_topic(client, project):
    found = ask(client, project, f"{BACKUP}\n\n{AGAIN}")["hints"]
    assert [(h["id"], h["own"]) for h in found] == [("kern-installation", AGAIN)]


def test_link_is_suggested_once(client, project):
    text = "Nach dem Einspielen des Updates die `Backup`-Dateien prüfen. Backups liegen im Netz, ein Backup je Tag."
    assert ask(client, project, text)["hints"] == []   # Abschnitte ohne Text erklären nichts
    write(client, project, "kern-backup", "Gesichert wird jede Nacht.")
    found = ask(client, project, text)["hints"]
    assert [(h["kind"], h["id"], h["word"]) for h in found] == [("link", "kern-backup", "Backups")]
    assert found[0]["before"] + "Backups liegen" in text
    assert ask(client, project, text + " Siehe [hier](#kern-backup).")["hints"] == []


def test_defined_term_is_a_link_target(client, project):
    write(client, project, "kern-entitaeten", "**Buchungssatz** ist eine Zeile im Journal.")
    assert ask(client, project, "Jeder Buchungssatz wird geprüft.")["hints"][0]["id"] == "kern-entitaeten"


def test_hidden_stays_hidden_for_this_account(client, project, member):
    other = member("Ben", kern=3)
    write(client, project, "kern-backup", BACKUP)
    key = ask(client, project, AGAIN)["hints"][0]["key"]
    assert client.put(f"{project}/topics/kern-installation/hidden-hints/{key}").status_code == 200
    now = ask(client, project, AGAIN + " Und mehr dazu.")
    assert now["hidden"] == 1 and all(h["key"] != key for h in now["hints"])
    assert ask(other, project, AGAIN)["hints"][0]["key"] == key
    client.delete(f"{project}/topics/kern-installation/hidden-hints")
    assert ask(client, project, AGAIN)["hidden"] == 0


def test_only_editors_get_hints(client, project, member):
    write(client, project, "kern-backup", BACKUP)
    reader = member("Lea", kern=2, auditor=3)
    for call in (reader.post(f"{project}/topics/kern-installation/hints", json={"text": AGAIN}),
                 reader.put(f"{project}/topics/kern-installation/hidden-hints/{'0' * 32}"),
                 reader.delete(f"{project}/topics/kern-installation/hidden-hints")):
        assert call.status_code == 404
    assert ask(reader, project, AGAIN, "auditor-faq")["hints"] == []   # nichts aus der vollständigen Dokumentation


def check(client, project, fake_llm, answer, own=AGAIN, text=None):
    fake_llm.answer = answer if isinstance(answer, str) else json.dumps(answer)
    key = ask(client, project, own)["hints"][0]["key"]
    return client.post(f"{project}/topics/kern-installation/hints/check", json={"text": own, "own": own, "key": key})


def test_model_checks_a_hint(client, project, fake_llm):
    write(client, project, "kern-backup", BACKUP)
    own = AGAIN + " Wie `sync.sh` läuft, zeigt Port 8770."
    good = {"urteil": "doppelt", "grund": "Dasselbe.", "vorschlag": "Siehe [Backup](#kern-backup) und [mehr](#auditor-faq), Port 8770."}
    found = check(client, project, fake_llm, "Gern:\n" + json.dumps(good), own).json()
    assert found == {"verdict": "double", "reason": "Dasselbe.", "text": "Siehe [Backup](#kern-backup) und mehr, Port 8770.", "lost": ["sync.sh"]}
    sent = fake_llm.requests[-1]["messages"]
    assert BACKUP in sent[1]["content"] and own in sent[1]["content"] and "[Backup](#kern-backup)" in sent[0]["content"]
    # Bei einem Widerspruch weiß das Modell nicht, was stimmt. Ein Vorschlag wird verworfen
    assert check(client, project, fake_llm, {**good, "urteil": "widerspruch"}).json()["text"] == ""
    assert check(client, project, fake_llm, "Keine Ahnung").status_code == 502


def test_check_respects_rights(client, project, member, fake_llm):
    write(client, project, "kern-backup", BACKUP)
    key = ask(client, project, AGAIN)["hints"][0]["key"]
    body = {"text": AGAIN, "own": AGAIN, "key": key}
    reader = member("Lea", kern=2, auditor=3)
    assert reader.post(f"{project}/topics/kern-installation/hints/check", json=body).status_code == 404
    assert reader.post(f"{project}/topics/auditor-faq/hints/check", json=body).status_code == 404   # kennt nur Absätze des eigenen Buchs
    assert not fake_llm.requests


@pytest.fixture
def embedder(monkeypatch):
    """KI-Server mit einem Modell, das Bedeutung kennt: Paare aus EXAMPLES["doppelt"] und BACKUP/OTHER liegen nah beieinander."""
    monkeypatch.setattr(config, "LLM_EMBED_MODEL", "bge-m3")
    monkeypatch.setitem(llm.embed.__globals__, "_paused_until", 0.0)
    vectors._memory.clear()
    vectors._limits.clear()
    near = [*vectors.EXAMPLES["doppelt"][1:], [BACKUP, AGAIN, OTHER]]
    state = {"status": 200, "calls": [], "blind": False}

    def handle(request):
        if request.method == "GET":
            return httpx.Response(200, json={"data": []})
        body = json.loads(request.content)
        state["calls"].append(body)
        if state["status"] != 200:
            return httpx.Response(state["status"], json={"error": {"message": "model not found"}})
        rows = []
        for text in body["input"]:
            group = next((i for i, g in enumerate(near) if text in g), None)
            v = [.01] * 400
            v[0 if state["blind"] else 20 + zlib.crc32(text.encode()) % 380 if group is None else group] = 1
            rows.append(v)
        return httpx.Response(200, json={"data": [{"index": i, "embedding": v} for i, v in enumerate(rows)]})
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **k: original(**{**k, "transport": httpx.MockTransport(handle)}))
    return state


def test_meaning_finds_other_words(client, project, embedder, data_dir):
    write(client, project, "kern-backup", BACKUP)
    asyncio.run(vectors.index(project.split("/")[-1]))
    assert ask(client, project, OTHER)["hints"][0]["id"] == "kern-backup"
    calls = len(embedder["calls"])
    ask(client, project, OTHER)
    assert len(embedder["calls"]) == calls   # derselbe Text wird nicht noch einmal berechnet
    # Was nicht mehr im Buch steht, verschwindet auch aus den Vektoren
    write(client, project, "kern-backup", "kurz", rev=1)
    asyncio.run(vectors.index(project.split("/")[-1]))
    assert sqlite3.connect(data_dir / "docsi.db").execute("SELECT COUNT(*) FROM vectors").fetchone() == (0,)


@pytest.mark.parametrize("broken", [{"status": 404}, {"status": 500}, {"blind": True}])
def test_without_a_good_model_words_still_work(client, project, embedder, broken):
    embedder.update(broken)
    write(client, project, "kern-backup", BACKUP)
    assert ask(client, project, OTHER)["hints"] == []
    assert ask(client, project, AGAIN)["hints"][0]["id"] == "kern-backup"
    assert broken.get("blind") or len(embedder["calls"]) == 1   # nach einem Fehler erst einmal Pause
    assert client.get("/api/health").json()["embed"] == {404: "missing", 500: "error"}.get(broken.get("status"), "weak")
