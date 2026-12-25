"""Eingang: einliefern, Rechte, übernehmen. Und die wichtigste Regel: Nichts davon kommt je in ein Release."""
import asyncio
import io
import json
import zipfile

import pytest

import inbox
from conftest import browser, release, write

SECRET = "Geheimbesprechung Zebrafink"   # darf außerhalb der Working Version nirgends auftauchen


@pytest.fixture(autouse=True)
def search_by_hand(monkeypatch):
    """Im Test läuft die Suche nur, wenn der Test sie aufruft."""
    monkeypatch.setattr(inbox, "search_later", lambda project: None)


def search(project: str) -> None:
    asyncio.run(inbox._search(project.split("/")[-1]))


@pytest.fixture
def key(client, project):
    return client.post(f"{project}/inbox-keys", json={"name": "bloodhound"}).json()["key"]


def item(n: str = "a1", **more) -> dict:
    return {"id": n, "term": "decision", "text": f"Port 8780 is used ({SECRET}).", "quote": "Wir nehmen Port 8780 statt 8770.", "topic": "Betrieb", "date": "2026-12-01", **more}


def deliver(project: str, key: str, *items, current=None, source="jour-fixe.html", title=SECRET):
    return browser().post(f"/api/intake/{project.split('/')[-1]}", headers={"Authorization": f"Bearer {key}"},
                          json={"meeting": {"source": source, "title": title}, "items": list(items), "current": current or [i["id"] for i in items]})


def entries(client, project: str) -> list[dict]:
    return client.get(f"{project}/inbox").json()["entries"]


def verdict(*rows) -> str:
    return json.dumps({"stellen": list(rows)})


PORT = {"nr": 1, "urteil": "widerspruch", "sicher": True, "grund": "8770 gegen 8780", "vorschlag": "Die App läuft auf Port 8780.", "alt": "8770", "neu": "8780"}


# ---------- Schlüssel ----------
def test_key_only_delivers_and_only_into_its_projects(client, project, key, data_dir):
    head = {"Authorization": f"Bearer {key}"}
    other = client.post("/api/projects", data={"name": "Anderes"}).json()["id"]
    assert [p["name"] for p in browser().get("/api/intake", headers=head).json()["projects"]] == ["Shop"]
    assert deliver(project, key, item()).json() == {"new": 1, "changed": 0, "same": 0}
    assert deliver(f"/api/projects/{other}", key, item()).status_code == 404
    for path in (project, f"{project}/inbox", f"{project}/references", "/api/projects"):
        assert browser().get(path, headers=head).status_code == 401, path
    assert key.encode() not in (data_dir / "docsi.db").read_bytes(), "gespeichert ist nur der Hash"


def test_wrong_or_removed_key(client, project, key):
    assert deliver(project, "falsch", item()).status_code == 401
    key_id = client.get(f"{project}/inbox").json()["keys"][0]["id"]
    assert client.put(f"{project}/inbox-keys/{key_id}", json={"on": False}).status_code == 200
    assert deliver(project, key, item()).status_code == 404
    client.delete(f"/api/inbox-keys/{key_id}")
    assert deliver(project, key, item()).status_code == 401


def test_only_administrators_make_keys(client, project, member):
    writer = member("Autorin", kern=3)
    assert writer.post(f"{project}/inbox-keys", json={"name": "x"}).status_code == 403
    assert writer.get(f"{project}/inbox").json()["keys"] is None


def test_intake_works_from_a_container_without_login(client, project, key, monkeypatch):
    import main
    monkeypatch.setattr(main, "LOCAL_ACCOUNT", "Ich")
    host = {"Host": "host.docker.internal:8770"}
    assert browser().get("/api/projects", headers=host).status_code == 403
    assert browser().get("/api/intake", headers=host).status_code == 401
    assert browser().get("/api/intake", headers={**host, "Authorization": f"Bearer {key}"}).status_code == 200


# ---------- Einliefern ----------
def test_sending_again_changes_nothing(client, project, key):
    deliver(project, key, item())
    assert deliver(project, key, item()).json() == {"new": 0, "changed": 0, "same": 1}
    assert len(entries(client, project)) == 1


def test_new_wording_replaces_an_open_result(client, project, key):
    deliver(project, key, item())
    assert deliver(project, key, item("b2", text="The port is 8781.")).json()["changed"] == 1
    assert [e["text"] for e in entries(client, project)] == ["The port is 8781."]


def test_two_results_from_one_quote_stay_apart(client, project, key):
    deliver(project, key, item("a1", text="Port 8780 is used."), item("a2", text="Backups run daily."))
    assert deliver(project, key, item("a3", text="Backups run weekly."), current=["a1", "a3"]).json()["changed"] == 1
    assert sorted(e["text"] for e in entries(client, project)) == ["Backups run weekly.", "Port 8780 is used."]


def test_decided_results_are_never_overwritten(client, project, key):
    deliver(project, key, item("a1"), item("r1", term="risk", text="Der Lieferant fällt aus.", quote="x"))
    done, dropped = entries(client, project)
    client.patch(f"{project}/inbox/{done['id']}", json={"status": "done"})
    client.patch(f"{project}/inbox/{dropped['id']}", json={"status": "rejected"})
    deliver(project, key, item("a9", text="Port 8790 is used."), item("r9", term="risk", text="Der Lieferant fällt bald aus.", quote="x"))
    done, dropped = entries(client, project)
    assert (done["status"], done["text"], done["news"]) == ("done", item()["text"], "Port 8790 is used.")
    assert (dropped["status"], dropped["news"]) == ("rejected", "")
    client.patch(f"{project}/inbox/{done['id']}", json={"news": False})
    deliver(project, key, item("a9", text="Port 8790 is used."))
    assert entries(client, project)[0]["news"] == "", "ein geschlossener Hinweis kommt nicht wieder"


# ---------- Stellen ----------
def test_conflict_is_found_and_the_suggestion_applied(client, project, key, fake_llm):
    write(client, project, "kern-installation", "Erst lesen.\n\nDie App läuft auf Port 8770.")
    fake_llm.answer = verdict(PORT)
    deliver(project, key, item())
    search(project)
    entry = entries(client, project)[0]
    assert (entry["kind"], entry["search"]) == ("conflict", "judged")
    spot = entry["spots"][0]
    assert (spot["topic"], spot["text"], spot["sure"]) == ("kern-installation", "Die App läuft auf Port 8770.", True)
    assert client.post(f"{project}/references/{spot['id']}/apply", json={"text": spot["suggestion"]}).status_code == 200
    assert client.get(project).json()["edits"]["kern-installation"]["text"] == "Erst lesen.\n\nDie App läuft auf Port 8780."
    ref = client.get(f"{project}/references").json()["refs"][0]
    assert (ref["status"], ref["text"], ref["meeting"]) == ("confirmed", "Die App läuft auf Port 8780.", SECRET)


def test_one_unreadable_answer_does_not_lose_the_other_books(monkeypatch):
    spot = lambda book: {"book": book, "topic": f"{book}-x", "nr": "1", "title": "X", "about": "", "text": f"Port 8770 in {book}.", "kind": "text", "clear": True}   # noqa: E731

    async def candidates(says, spots):
        return spots

    async def judge(says, spots):
        if spots[0]["book"] == "b":
            raise inbox.llm.LLMAnswerError("unverständlich")
        return [{**s, "verdict": "conflict", "sure": True, "reason": "", "suggestion": "", "old": "", "new": ""} for s in spots]
    monkeypatch.setattr(inbox.conflicts, "candidates", candidates)
    monkeypatch.setattr(inbox.conflicts, "judge", judge)
    entry = {"term": "decision", "text": "Port 8780", "quote": ""}
    found, state, note, broken = asyncio.run(inbox._look(entry, [spot("a"), spot("b"), spot("c")], ""))
    assert [(f["book"], f["verdict"]) for f in found] == [("a", "conflict"), ("c", "conflict"), ("b", "related")]
    assert (state, note, broken) == ("judged", inbox.places.PARTLY, "")


def test_table_cell_is_changed_only_when_it_is_still_there(client, project, key, fake_llm):
    table = {"caption": "Einstellungen", "head": 1, "rows": [[{"t": "Name"}, {"t": "Standard"}], [{"t": "APP_PORT", "m": 1}, {"t": "8770"}]]}
    write(client, project, "kern-configuration", "", tables=[table])
    fake_llm.answer = verdict(PORT)
    deliver(project, key, item("a1", text="APP_PORT changes from 8770 to 8780."))
    search(project)
    spot = entries(client, project)[0]["spots"][0]
    assert (spot["kind"], spot["suggestion"]) == ("table", "APP_PORT | 8780")
    assert client.post(f"{project}/references/{spot['id']}/apply", json={"text": "x"}).status_code == 200
    cells = client.get(project).json()["edits"]["kern-configuration"]["tables"][0]["rows"][1]
    assert cells == [{"t": "APP_PORT", "m": 1}, {"t": "8780"}]
    assert client.post(f"{project}/references/{spot['id']}/apply", json={"text": "x"}).status_code == 409


def test_changed_text_is_not_overwritten(client, project, key, fake_llm):
    write(client, project, "kern-installation", "Die App läuft auf Port 8770.")
    fake_llm.answer = verdict(PORT)
    deliver(project, key, item())
    search(project)
    spot = entries(client, project)[0]["spots"][0]
    write(client, project, "kern-installation", "Die App läuft auf Port 9000.", rev=1)
    assert entries(client, project)[0]["spots"] == [], "was nicht mehr dasteht, zeigt der Eingang nicht"
    assert client.post(f"{project}/references/{spot['id']}/apply", json={"text": "Neu"}).status_code == 409


def test_without_ai_places_are_shown_but_no_conflict_is_claimed(client, project, key, fake_llm):
    write(client, project, "kern-installation", "Die App läuft auf Port 8770.")
    fake_llm.status = 500
    deliver(project, key, item(), item("a2", text="The port 8770 is closed."))
    search(project)
    found = entries(client, project)
    assert {e["search"] for e in found} == {"words"} and all("KI-Fehler" in e["note"] for e in found)
    assert {(s["verdict"], s["sure"]) for e in found for s in e["spots"]} == {("related", False)}
    assert len(fake_llm.requests) == 1, "nach einem Fehler wartet nicht jedes Ergebnis noch einmal"


def test_model_sees_one_book_at_a_time(client, project, key, fake_llm):
    write(client, project, "kern-installation", "Die App läuft auf Port 8770. KERNWISSEN")
    write(client, project, "auditor-einleitung", "Geprüft wird Port 8770. PRUEFWISSEN")
    fake_llm.answer = verdict()
    deliver(project, key, item())
    search(project)
    prompts = [r["messages"][-1]["content"] for r in fake_llm.requests]
    assert len(prompts) == 2 and not any("KERNWISSEN" in p and "PRUEFWISSEN" in p for p in prompts)


# ---------- Rechte ----------
def test_inbox_needs_the_right_to_edit_the_complete_documentation(client, project, key, member):
    deliver(project, key, item())
    entry = entries(client, project)[0]["id"]
    for person in (member("Leserin", kern=2), member("Prüfer", auditor=3), member("Fremde")):
        assert person.get(f"{project}/inbox").status_code == 404
        for method, path, body in (("PATCH", f"inbox/{entry}", {"status": "done"}), ("POST", f"inbox/{entry}/search", None), ("POST", f"inbox/{entry}/wording", {"topic": "auditor-einleitung"}),
                                   ("POST", f"inbox/{entry}/take", {"topic": "auditor-einleitung", "text": "x"})):
            assert person.request(method, f"{project}/{path}", json=body).status_code == 404, path


def test_places_in_books_one_may_not_read_stay_hidden(client, project, key, member, fake_llm):
    write(client, project, "auditor-einleitung", "Geprüft wird Port 8770.")
    fake_llm.answer = verdict(PORT)
    deliver(project, key, item())
    search(project)
    assert entries(client, project)[0]["kind"] == "conflict"
    writer = member("Autorin", kern=3)
    entry = entries(writer, project)[0]
    assert (entry["spots"], entry["kind"]) == ([], "new")
    assert writer.get(f"{project}/references").json()["refs"] == []
    spot = entries(client, project)[0]["spots"][0]["id"]
    assert writer.patch(f"{project}/references/{spot}", json={"status": "confirmed"}).status_code == 404
    assert writer.post(f"{project}/inbox/{entry['id']}/take", json={"topic": "auditor-einleitung", "text": "x"}).status_code == 404


def test_readers_see_only_confirmed_references(client, project, key, member, fake_llm):
    write(client, project, "kern-installation", "Die App läuft auf Port 8770.")
    fake_llm.answer = verdict(PORT)
    deliver(project, key, item())
    search(project)
    reader, outside = member("Leserin", kern=2), member("Abnehmer", kern=1)
    assert client.get(f"{project}/references").json()["refs"][0]["status"] == "found"
    assert reader.get(f"{project}/references").json() == {"refs": [], "inbox": None}
    spot = entries(client, project)[0]["spots"][0]["id"]
    assert reader.patch(f"{project}/references/{spot}", json={"status": "confirmed"}).status_code == 404
    client.patch(f"{project}/references/{spot}", json={"status": "confirmed"})
    assert [r["id"] for r in reader.get(f"{project}/references").json()["refs"]] == [spot]
    assert outside.get(f"{project}/references").json()["refs"] == [], "wer nur Releases liest, erfährt nichts"


# ---------- Übernehmen ----------
def test_take_adds_a_paragraph_and_keeps_the_origin_beside_it(client, project, key):
    write(client, project, "kern-entscheidungen", "Bisher.\n", title="Beschlüsse")
    deliver(project, key, item())
    entry = entries(client, project)[0]
    assert entry["target"] == "kern-entscheidungen"
    assert client.post(f"{project}/inbox/{entry['id']}/take", json={"topic": "kern-entscheidungen", "text": "Die App nutzt Port 8780."}).status_code == 200
    saved = client.get(project).json()["edits"]["kern-entscheidungen"]
    assert (saved["title"], saved["text"]) == ("Beschlüsse", "Bisher.\n\nDie App nutzt Port 8780.")
    assert entries(client, project)[0]["status"] == "done"
    assert client.get(f"{project}/references").json()["refs"][0]["text"] == "Die App nutzt Port 8780."


def test_wording_by_the_model_saves_nothing(client, project, key, fake_llm):
    deliver(project, key, item())
    fake_llm.answer = "Die App nutzt einen anderen Port, siehe [hier](https://boese.example)."
    answer = client.post(f"{project}/inbox/{entries(client, project)[0]['id']}/wording", json={"topic": "kern-entscheidungen"}).json()
    assert answer["text"] == "Die App nutzt einen anderen Port, siehe hier." and "8780" in answer["lost"]
    assert "kern-entscheidungen" not in client.get(project).json()["edits"]


# ---------- Die feste Regel ----------
def test_nothing_from_a_meeting_ever_reaches_a_release(client, project, key, fake_llm):
    """Release, Export, Vergleich, Änderungen und „Buch fragen“ bleiben frei von Verweisen, auch in der Working Version, wo sie die App verlassen."""
    write(client, project, "kern-installation", "Die App läuft auf Port 8770.")
    first = release(client, project)
    fake_llm.answer = verdict(PORT)
    deliver(project, key, item(topic=SECRET, warning=SECRET))
    search(project)
    entry = entries(client, project)[0]
    client.post(f"{project}/references/{entry['spots'][0]['id']}/apply", json={"text": "Die App läuft auf Port 8780."})
    client.post(f"{project}/inbox/{entry['id']}/take", json={"topic": "kern-entscheidungen", "text": "Der Port ist 8780."})
    refs = client.get(f"{project}/references").json()["refs"]
    assert len(refs) == 2 and all(SECRET in r["says"] and r["meeting"] == SECRET for r in refs)

    review = client.get(f"{project}/books/kern/changes").text
    second = release(client, project)
    places = {"Vergleich": review, "Stand des Projekts": client.get(project).text}
    for name, release_id in (("altes Release", first), ("neues Release", second)):
        places[name] = client.get(f"{project}/releases/{release_id}").text
    for name, path in (("Export Release", f"?release={second}"), ("Export Working Version", ""), ("Export mit Referenz", "?reference=true")):
        archive = zipfile.ZipFile(io.BytesIO(client.get(f"{project}/books/kern/export{path}").content))
        places[name] = "\n".join(archive.read(n).decode("utf-8", "replace") for n in archive.namelist())
    for name, chosen in (("Chat Release", second), ("Chat Working Version", None)):
        fake_llm.requests.clear()
        assert client.post(f"{project}/books/kern/chat", json={"question": "Welcher Port?", "history": [], "release": chosen}).status_code == 200
        places[name] = json.dumps(fake_llm.requests, ensure_ascii=False)
    for name, text in places.items():
        assert "8780" in text or name == "altes Release", f"{name}: der übernommene Satz selbst gehört hinein"
        for word in (SECRET, "Zebrafink", entry["id"], refs[0]["id"], "jour-fixe"):
            assert word not in text, f"{name} enthält {word}"

