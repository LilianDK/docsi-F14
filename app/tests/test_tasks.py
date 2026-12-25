"""Bücher initial befüllen und Aufgaben, wenn sich die vollständige Dokumentation ändert."""
import asyncio
import json

import pytest
from conftest import release, write

import fill
import tasks

PORT = "Die App lauscht auf Port 8000 und nimmt dort Anfragen aus dem Browser entgegen."
NEW = PORT.replace("8000", "9000")
GUIDE = "Öffnen Sie im Browser die App auf Port 8000 und melden Sie sich dort an."


def pid(project):
    return project.split("/")[-1]


def work(project):
    asyncio.run(fill._work(pid(project)))


def look(project):
    asyncio.run(tasks.look(pid(project), calm=0))


def listed(client, project, status="open"):
    answer = client.get(f"{project}/tasks")
    assert answer.status_code == 200, answer.text
    return [t for t in answer.json()["tasks"] if t["status"] == status]


@pytest.fixture
def quiet(monkeypatch):
    """Die Arbeit im Hintergrund startet nur der Test."""
    monkeypatch.setattr(fill, "later", lambda _: None)


# ---------- Vergleichen ----------
@pytest.mark.parametrize("a, b, yes", [
    ("Das **Backup** läuft nachts.", "Das Backup läuft nachts!", True), ("Die Anmeldnug ist nötig.", "Die Anmeldung ist nötig.", False), ("Die Anmeldun ist nötig.", "Die Anmeldung ist nötig.", True),
    ("Port 8000 gilt.", "Port 8001 gilt.", False), ("Die Prüfung ist aktiviert.", "Die Prüfung ist deaktiviert.", False), ("Das ist erlaubt.", "Das ist nicht erlaubt.", False)])
def test_only_format_and_typos_are_no_change(a, b, yes):
    assert tasks.same(a, b) is yes


def test_changes_are_paired():
    old, new = [[t, t] for t in (PORT, "Bleibt gleich.", "Fällt weg, weil es niemand braucht.")], [[t, t] for t in ("Bleibt gleich.", NEW, "Ganz neu und ohne Vorgänger im Text.")]
    assert sorted(tasks.changes(old, new)) == sorted([[PORT, NEW], ["", "Ganz neu und ohne Vorgänger im Text."], ["Fällt weg, weil es niemand braucht.", ""]])
    assert tasks.changes(old, old[::-1]) == []   # nur umgestellt


# ---------- Initial befüllen ----------
def test_fill_writes_only_empty_sections_as_drafts(client, project, fake_llm, quiet):
    url = f"{project}/books/auditor/fill"
    assert client.post(url, json={"topics": ["auditor-einleitung"]}).status_code == 409   # noch keine Quelle
    write(client, project, "kern-installation", PORT)
    write(client, project, "auditor-faq", "Steht schon da.")
    before = client.get(url).json()
    assert before["source"] == 1 and {t["id"]: t["chosen"] for t in before["topics"]}["auditor-faq"] is False
    nr = next(t["nr"] for t in client.get(f"{project}/tasks").json()["topics"] if t["id"] == "auditor-faq")
    assert nr
    client.post(url, json={"topics": ["auditor-einleitung", "auditor-faq"]})
    fake_llm.answer = "Die App nutzt [Port 8000](#kern-installation).\n\nWeggelassen: ein Passwort\nQuellen: 3"
    work(project)
    state = client.get(project).json()
    assert state["edits"]["auditor-einleitung"]["text"] == "Die App nutzt Port 8000." and state["edits"]["auditor-faq"]["text"] == "Steht schon da."
    assert state["drafts"]["auditor-einleitung"] == {"note": "Bewusst weggelassen: ein Passwort", "sources": [{"id": "kern-installation", "nr": "3", "title": "Installation"}]}
    assert PORT in str(fake_llm.requests[0]) and "Auditor" in str(fake_llm.requests[0])
    # Die Prüfung vor dem Release nennt den Entwurf, bis ihn jemand geprüft hat
    assert "draft" in {p["kind"] for p in client.get(f"{project}/books/auditor/check").json()["points"]}
    assert client.put(f"{project}/topics/auditor-einleitung/checked").status_code == 200
    assert client.get(project).json()["drafts"] == {}


def test_fill_says_when_there_is_nothing_or_the_ai_is_down(client, project, fake_llm, quiet):
    write(client, project, "kern-installation", PORT)
    url = f"{project}/books/auditor/fill"
    client.post(url, json={"topics": ["auditor-einleitung", "auditor-faq"]})
    fake_llm.answer = "NICHTS"
    work(project)
    now = {t["id"]: t for t in client.get(url).json()["topics"]}
    assert now["auditor-faq"]["status"] == "nothing" and now["auditor-faq"]["empty"]
    fake_llm.status = 500
    client.post(url, json={"topics": ["auditor-einleitung", "auditor-faq"]})
    asked = len(fake_llm.requests)
    work(project)
    after = client.get(url).json()
    assert after["running"] == 0 and {t["status"] for t in after["topics"] if t["id"] in ("auditor-einleitung", "auditor-faq")} == {"failed"}
    assert len({json.dumps(r["messages"]) for r in fake_llm.requests[asked:]}) == 1   # nicht jeden Abschnitt vergeblich fragen


def test_fill_needs_both_rights(client, project, member):
    write(client, project, "kern-installation", PORT)
    url = f"{project}/books/auditor/fill"
    assert member("Ohne Hauptbuch", auditor=3).get(url).status_code == 404
    assert member("Nur lesen", auditor=2, kern=3).post(url, json={"topics": ["auditor-faq"]}).status_code == 404
    assert client.get(f"{project}/books/kern/fill").status_code == 409


# ---------- Aufgaben ----------
def test_change_makes_a_task_and_taking_it_back_removes_it(client, project):
    write(client, project, "kern-installation", PORT)
    write(client, project, "auditor-anleitungen", GUIDE)
    look(project)
    first = listed(client, project)
    assert [t["changes"] for t in first] == [[["", PORT]]]   # neu, und ein Buch mit Text gibt es nur eins
    client.patch(f"{project}/tasks/{first[0]['id']}", json={"status": "done"})
    write(client, project, "kern-installation", PORT.replace("Port 8000", "**Port 8000**"), rev=1)
    look(project)
    assert listed(client, project) == []   # nur Format
    write(client, project, "kern-installation", NEW, rev=2)
    look(project)
    task = listed(client, project)[0]
    assert task["source"]["id"] == "kern-installation" and task["changes"][0][1] == NEW and client.get(project).json()["tasks"]["auditor"]
    write(client, project, "kern-installation", PORT, rev=3)
    look(project)
    assert listed(client, project) == [] and client.get(project).json()["tasks"] == {}


def test_task_with_a_place_is_applied(client, project, fake_llm):
    write(client, project, "kern-installation", PORT)
    look(project)
    write(client, project, "auditor-anleitungen", GUIDE)
    fake_llm.answer = json.dumps({"stellen": [{"nr": 1, "urteil": "widerspruch", "sicher": True, "grund": "Anderer Port.", "vorschlag": GUIDE.replace("8000", "9000"), "alt": "8000", "neu": "9000"}]})
    write(client, project, "kern-installation", NEW, rev=1)
    look(project)
    task, = listed(client, project)
    assert task["where"]["id"] == "auditor-anleitungen" and task["spot"]["verdict"] == "conflict" and not task["spot"]["gone"]
    assert "task" in {p["kind"] for p in client.get(f"{project}/books/auditor/check").json()["points"]}
    assert client.post(f"{project}/tasks/{task['id']}/apply", json={"text": task["spot"]["suggestion"]}).status_code == 200
    assert "9000" in client.get(project).json()["edits"]["auditor-anleitungen"]["text"]
    done, = listed(client, project, "done")
    assert done["who"] == "Chefin"
    # Weder Aufgaben noch Entwürfe stehen im Release
    kept = json.dumps(client.get(f"{project}/releases/{release(client, project, 'auditor')}").json()["content"])
    assert "Anderer Port" not in kept and "tasks" not in kept


def test_ignoring_needs_a_reason_and_stays_decided(client, project):
    write(client, project, "auditor-anleitungen", "Etwas ganz anderes steht hier, es geht um Berichte und Fristen.")
    write(client, project, "kern-installation", PORT)
    write(client, project, "kern-konfiguration" if "kern-konfiguration" in str(client.get(project).json()["books"]) else "kern-backup", "Noch etwas, das für alle Leser neu ist und hier zum ersten Mal steht.")
    look(project)
    task = next(t for t in listed(client, project) if t["source"]["id"] == "kern-installation")
    assert client.patch(f"{project}/tasks/{task['id']}", json={"status": "ignored"}).status_code == 409
    assert client.patch(f"{project}/tasks/{task['id']}", json={"status": "ignored", "reason": "Nur für Betrieb."}).status_code == 200
    write(client, project, "kern-installation", f"{PORT}\n\nZusätzlich gibt es jetzt eine Prüfung der Verbindung beim Start.", rev=1)
    look(project)
    again = next(t for t in listed(client, project) if t["source"]["id"] == "kern-installation")
    assert len(again["changes"]) == 1 and "Prüfung der Verbindung" in again["changes"][0][1]


def test_new_paragraph_goes_into_the_right_book(client, project, fake_llm):
    write(client, project, "auditor-anleitungen", "Etwas ganz anderes steht hier, es geht um Berichte und Fristen.")
    write(client, project, "kern-installation", PORT)
    fake_llm.answer = '{"stellen": []}'
    look(project)
    task, = listed(client, project)
    fake_llm.answer = "Die App antwortet auf Port 8000."
    said = client.post(f"{project}/tasks/{task['id']}/wording", json={"topic": "auditor-referenz"}).json()
    assert said["text"] == "Die App antwortet auf Port 8000."
    assert client.post(f"{project}/tasks/{task['id']}/take", json={"topic": "kern-backup", "text": "x"}).status_code == 409
    assert client.post(f"{project}/tasks/{task['id']}/take", json={"topic": "auditor-referenz", "text": said["text"]}).status_code == 200
    assert client.get(project).json()["edits"]["auditor-referenz"]["text"] == said["text"] and listed(client, project) == []


def test_without_the_main_book_only_the_fact_is_shown(client, project, member):
    write(client, project, "auditor-anleitungen", GUIDE)
    write(client, project, "kern-installation", NEW)
    look(project)
    writer, reader = member("Nur Auditor", auditor=3), member("Liest", auditor=2, kern=2)
    seen = writer.get(f"{project}/tasks")
    assert seen.status_code == 200 and len(seen.json()["tasks"]) == 1
    assert "9000" not in seen.text and seen.json()["tasks"][0]["changes"] is None
    assert reader.get(f"{project}/tasks").status_code == 404
    assert reader.patch(f"{project}/tasks/{seen.json()['tasks'][0]['id']}", json={"status": "done"}).status_code == 404
