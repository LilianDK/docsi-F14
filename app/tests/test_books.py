"""Texte, Kommentare, Deckblatt, Releases, Chat und KI-Entwurf."""
import sqlite3

import books
import config
import database as db
import pytest
from conftest import release, write

TABLE = {"caption": "Ports", "head": 1, "rows": [[{"t": "Dienst"}, {"t": "Port"}], [{"t": "Web"}, {"t": "8770"}]]}
PNG = b"\x89PNG\r\n\x1a\n" + b"y" * 20


def test_state_is_sent_only_when_it_changed(client, project):
    first = client.get(project)
    assert client.get(project, headers={"If-None-Match": first.headers["etag"]}).status_code == 304
    write(client, project, "kern-installation", "neu")
    assert client.get(project, headers={"If-None-Match": first.headers["etag"]}).json()["edits"]["kern-installation"]["text"] == "neu"


def test_second_writer_gets_the_current_text(client, project):
    assert write(client, project, "kern-installation", "eins").json()["rev"] == 1
    late = write(client, project, "kern-installation", "zwei")
    assert late.status_code == 409 and late.json()["current"]["text"] == "eins"
    assert write(client, project, "kern-installation", "zwei", rev=1).json()["rev"] == 2


def test_tables_are_brought_into_shape(client, project):
    odd = {"rows": [[{"t": "a", "c": 9, "r": 9, "f": 77, "x": "<script>"}, {"t": "b"}], [None, None], [{"t": "c"}]], "head": 1, "widths": [1]}
    saved = write(client, project, "kern-installation", "", tables=[odd]).json()["tables"][0]
    assert saved["rows"] == [[{"t": "a", "c": 2, "r": 3}, None], [None, None], [None, None]]
    assert saved["head"] == 3 and saved["widths"] == []
    assert write(client, project, "kern-installation", "", rev=1, tables=[{"rows": [[{}] * 61]}]).status_code == 400
    assert write(client, project, "kern-installation", "", rev=1, tables=[{"rows": "nein"}]).status_code == 400


def test_release_never_changes(client, project, data_dir):
    write(client, project, "kern-installation", "alt", tables=[TABLE])
    first = release(client, project, note="Start")
    before = client.get(f"{project}/releases/{first}").text
    write(client, project, "kern-installation", "neu", rev=1)
    assert client.get(f"{project}/releases/{first}").text == before and "Ports" in before
    with pytest.raises(sqlite3.IntegrityError, match="unveränderlich"):
        sqlite3.connect(data_dir / "docsi.db").execute("UPDATE releases SET content = ''")


def test_review_before_release(client, project, member):
    url = f"{project}/books/kern"
    write(client, project, "kern-installation", "Archiv entpacken.")
    first = client.get(f"{url}/changes").json()
    assert first["changes"] is None and not first["same"]   # erstes Release, nichts zu vergleichen
    release(client, project)
    assert client.get(f"{url}/changes").json()["same"]
    write(client, project, "kern-installation", "Archiv prüfen.", rev=1)
    seen = client.get(f"{url}/changes").json()
    assert seen["changes"]["summary"] == "1 geändert" and seen["changes"]["from"]["n"] == 1
    # Ändert jemand etwas nach dem Prüfen, wird nichts Ungesehenes eingefroren
    write(client, project, "kern-installation", "Archiv löschen.", rev=2)
    assert client.post(f"{url}/releases", json={"stand": seen["stand"]}).status_code == 409
    now = client.get(f"{url}/changes").json()
    assert client.post(f"{url}/releases", json={"stand": now["stand"], "why": "Test"}).status_code == 200
    assert member("Lea", kern=1).get(f"{url}/changes").status_code == 404   # nur Releases, keine Working Version


def test_changes_since_last_release(client, project):
    write(client, project, "kern-installation", "Zuerst das Archiv entpacken und dann starten.", tables=[TABLE])
    first = release(client, project)
    assert client.get(f"{project}/releases/{first}").json()["changes"] is None
    assert client.post(f"{project}/books/kern/releases", json={}).status_code == 409   # nichts geändert
    write(client, project, "kern-installation", "Zuerst das Archiv prüfen und dann starten.", rev=1, title="Einrichtung", tables=[TABLE])
    write(client, project, "kern-configuration", "", tables=[TABLE])
    client.put(f"{project}/books/kern/cover", json={"settings": {"title": "Handbuch"}, "rev": 0})
    changes = client.get(f"{project}/releases/{release(client, project)}").json()["changes"]
    entry, added = changes["list"]
    assert entry["kinds"] == ["geaendert", "umbenannt"] and {"op": "ins", "t": "prüfen"} in entry["lines"][0]
    assert added["id"] == "kern-configuration" and changes["cover"] and changes["from"]["n"] == 1
    # Nur Farbe einer Zelle
    colored = {**TABLE, "rows": [TABLE["rows"][0], [{"t": "Web", "f": 2}, {"t": "8770"}]]}
    write(client, project, "kern-configuration", "", rev=1, tables=[colored])
    changes = client.get(f"{project}/releases/{release(client, project)}").json()["changes"]
    assert [e["lines"] for e in changes["list"]] == [[[{"op": "", "t": "Nur die Gestaltung der Tabelle wurde geändert."}]]]


def test_cover_and_images(client, project):
    url = f"{project}/books/kern"
    assert client.post(f"{url}/images", files={"file": ("a.svg", b"<svg onload='x'/>")}).status_code == 400
    image = client.post(f"{url}/images", files={"file": ("a.png", PNG)}).json()["id"]
    saved = client.put(f"{url}/cover", json={"settings": {"title": "Handbuch", "org": "", "logo": image, "hide": {"release": True}}, "rev": 0}).json()
    assert saved == {"settings": {"title": "Handbuch", "logo": image, "hide": {"release": True}}, "rev": 1}
    assert client.put(f"{url}/cover", json={"settings": {}, "rev": 0}).status_code == 409
    assert client.put(f"{url}/cover", json={"settings": {"image": "f" * 32}, "rev": 1}).status_code == 404
    response = client.get(f"{url}/images/{image}")
    assert response.content == PNG and response.headers["content-type"] == "image/png" and response.headers["x-content-type-options"] == "nosniff"


def test_release_keeps_the_standard_picture(client, project, tmp_path, monkeypatch):
    monkeypatch.setattr(books, "PICTURES", tmp_path)
    (tmp_path / "einstieg.jpg").write_bytes(b"\xff\xd8\xffALT")
    (tmp_path.parent / "geheim.jpg").write_bytes(b"\xff\xd8\xffGEHEIM")
    look = client.get(f"{project}/releases/{release(client, project, brand={'name': 'Haus', 'logo': '..'})}").json()["look"]
    (tmp_path / "einstieg.jpg").write_bytes(b"\xff\xd8\xffNEU")
    assert look["brand"] == "Haus" and "logo" not in look
    assert client.get(f"{project}/books/kern/images/{look['image']}").content.endswith(b"ALT")
    assert client.post(f"{project}/books/auditor/releases", json={"brand": {"logo": "../geheim.jpg"}}).status_code == 422


def test_removed_user_comes_back_with_all_texts(client, project):
    write(client, project, "auditor-einleitung", "bleibt")
    client.delete("/api/audiences/auditor")
    assert [b["id"] for b in client.get(project).json()["books"]] == ["kern", "endnutzer"]
    client.put("/api/audiences/auditor", json={"name": "Auditor", "description": "Prüft"})
    assert client.get(project).json()["edits"]["auditor-einleitung"]["text"] == "bleibt"
    assert client.put("/api/audiences/kern", json={"name": "x", "description": ""}).status_code == 404
    assert client.put(f"/api/audiences/u{'0' * 16}", json={"name": "Neu", "description": ""}).status_code == 200
    assert [b["title"] for b in client.get(project).json()["books"]][-1] == "Dokumentation für Neu"


def test_comments(client, project):
    root, answer = "1" * 32, "2" * 32
    add = lambda **body: client.post(f"{project}/comments", json=body)
    assert add(id=root, topic="kern-installation", text="Stimmt das?", quote="entpacken", start=3).status_code == 200
    assert add(id=root, topic="kern-installation", text="doppelt").status_code == 409
    assert add(id=answer, topic="kern-configuration", text="Ja", parent=root).status_code == 404
    assert add(id=answer, topic="kern-installation", text="Ja", parent=root).status_code == 200
    assert client.delete(f"{project}/comments/{root}").status_code == 409   # hat schon eine Antwort
    client.patch(f"{project}/comments/{root}", json={"done": True})
    found = client.get(project).json()["comments"]
    assert found[root]["done"] and found[root]["quote"] == "entpacken" and found[answer]["parent"] == root


def test_chat_sends_exactly_one_book(client, project, fake_llm):
    write(client, project, "kern-installation", "NUR-IM-KERN")
    write(client, project, "auditor-einleitung", "Siehe [Glossar](#auditor-glossar)", tables=[TABLE])
    fake_llm.answer = "Steht in [1]."
    answer = client.post(f"{project}/books/auditor/chat", json={"question": "Wozu?", "history": [{"role": "user", "content": "Hallo"}]}).json()
    assert answer["text"] == "Steht in [1]."
    sent = str(fake_llm.requests)
    assert "Web | 8770" in sent and "Glossar (siehe [9])" in sent and "Hallo" in sent
    assert "NUR-IM-KERN" not in sent and "shop.cart" not in sent


def test_chat_about_a_release_knows_the_changes(client, project, fake_llm):
    release(client, project)
    write(client, project, "kern-installation", "GANZ-NEU")
    second = release(client, project)
    write(client, project, "kern-installation", "NOCH-NICHT-FREI", rev=1)
    client.post(f"{project}/books/kern/chat", json={"question": "Was ist neu?", "release": second})
    sent = str(fake_llm.requests)
    assert "GANZ-NEU" in sent and "gegenüber Release 1" in sent and "NOCH-NICHT-FREI" not in sent


def test_draft_uses_audience_core_and_code_and_saves_nothing(client, project, fake_llm):
    write(client, project, "kern-installation", "Archiv entpacken")
    write(client, project, "auditor-anleitungen", "[Tabelle 1]", tables=[TABLE])
    fake_llm.answer = "Vorher:\n\n| A | **B** |\n| :-- | --: |\n| 1 | `x` |\n\nNachher."
    draft = client.post(f"{project}/topics/auditor-anleitungen/draft").json()
    assert draft["text"] == "Vorher:\n\n[Tabelle 2]\n\nNachher."
    assert draft["tables"][0]["rows"] == [[{"t": "A"}, {"t": "B", "b": 1, "a": "r"}], [{"t": "1"}, {"t": "x", "m": 1, "a": "r"}]]
    system, user = (m["content"] for m in fake_llm.requests[0]["messages"])
    assert "Auditor" in system and "Kennt Normen" in system
    assert "Archiv entpacken" in user and "shop.cart" in user and "_secret" not in user and "Web | 8770" in user
    assert client.get(project).json()["edits"]["auditor-anleitungen"]["text"] == "[Tabelle 1]"


def test_llm_problems_are_explained(client, project, fake_llm, monkeypatch):
    fake_llm.status = 500
    failed = client.post(f"{project}/topics/kern-installation/draft")
    assert failed.status_code == 502 and "kaputt" in failed.json()["detail"]
    fake_llm.status, fake_llm.finish_reason = 200, "length"
    monkeypatch.setattr(config, "LLM_MAX_CHARS", 20)
    draft = client.post(f"{project}/topics/kern-installation/draft").json()
    assert draft["truncated"] and draft["cut_off"]


def test_new_code_keeps_the_texts(client, project):
    write(client, project, "kern-installation", "bleibt")
    assert client.put(f"{project}/source", files={"files": ("neu.py", b'"""Neu."""')}).status_code == 200
    state = client.get(project).json()
    assert state["source"]["modules"] == 1 and state["edits"]["kern-installation"]["text"] == "bleibt"
    assert client.put(f"{project}/source", files={"files": ("a.txt", b"x")}).status_code == 400


def test_a_removed_project_waits_in_the_trash(client, project):
    project_id, name = project.rsplit("/", 1)[1], client.get("/api/projects").json()[0]["name"]
    write(client, project, "kern-installation", "bleibt")
    trash = f"/api/trash/{project_id}"
    assert client.post(f"{project}/remove", json={"name": "falsch"}).status_code == 409 and client.get(project).status_code == 200
    assert client.post(f"{trash}/erase", json={"name": name}).status_code == 404          # nur aus dem Papierkorb
    assert client.post(f"{project}/remove", json={"name": name}).status_code == 200
    assert client.get("/api/projects").json() == [] and client.get("/api/trash").json()[0]["name"] == name
    assert client.get(project).status_code == 404
    assert client.put(f"{project}/topics/kern-installation", json={"title": "", "text": "x", "tables": [], "rev": 1}).status_code == 404
    assert client.post(f"{trash}/restore").status_code == 200 and client.get(project).json()["edits"]["kern-installation"]["text"] == "bleibt"
    client.post(f"{project}/remove", json={"name": name})
    assert client.post(f"{trash}/erase", json={"name": "falsch"}).status_code == 409
    assert client.post(f"{trash}/erase", json={"name": name}).status_code == 200 and client.get("/api/trash").json() == []


def test_the_trash_is_emptied_after_thirty_days(client, project):
    project_id, name = project.rsplit("/", 1)[1], client.get("/api/projects").json()[0]["name"]
    client.post(f"{project}/remove", json={"name": name})
    assert books.empty_trash() == 0
    with db.write() as c:
        c.execute("UPDATE projects SET removed = ? WHERE id = ?", (db.now(-31), project_id))
    assert books.empty_trash() == 1 and client.get("/api/trash").json() == []


def test_health_and_notes(client, fake_llm):
    assert client.get("/api/health").json()["llm"] == "ok"
    about = client.get("/api/about").json()
    assert about["versions"][0]["version"] == about["version"] == client.get("/api/session").json()["version"], "Bitte RELEASE_NOTES.md ergänzen"
    assert all(v["text"] for v in about["versions"]) and len({v["version"] for v in about["versions"]}) == len(about["versions"])
    assert {"fastapi", "pdfmake"} <= {p["name"] for p in about["parts"]} and all(p["license"] for p in about["parts"])
    assert client.get("/api/sbom").json()["bomFormat"] == "CycloneDX"


def test_first_audiences_are_there_once(client, project):
    def names():
        return [b["title"] for b in client.get(project).json()["books"]][1:]
    assert names() == ["Dokumentation für Auditor", "Dokumentation für Endnutzer"]
    client.delete("/api/audiences/endnutzer")
    books.first_audiences()
    assert names() == ["Dokumentation für Auditor"]   # entfernt bleibt entfernt


def test_own_audience_for_users_is_not_doubled(client, project):
    with db.write() as c:
        c.execute("DELETE FROM audiences WHERE id = 'endnutzer'")
    client.put(f"/api/audiences/u{'1' * 16}", json={"name": "Anwender", "description": "Meine"})
    books.first_audiences()
    assert [b["title"] for b in client.get(project).json()["books"]][1:] == ["Dokumentation für Auditor", "Dokumentation für Anwender"]


def test_release_holds_only_listed_fields():
    topic = {"id": "kern-a", "type": "concept", "title": "A", "text": "x", "verweis": "intern"}
    content = books._content({"title": "B", "cover": {}, "audience": {"name": "geheim"}, "verweise": ["intern"], "chapters": [{**topic, "sections": [topic]}]})
    assert "intern" not in content and "geheim" not in content and "kern-a" in content


def test_release_list_spans_projects_but_not_rights(client, project, member):
    release(client, project)
    write(client, project, "kern-installation", "Neu")
    second = release(client, project)
    release(client, project, "auditor")
    other = f"/api/projects/{client.post('/api/projects', data={'name': 'Lager'}).json()['id']}"
    newest = release(client, other)
    found = client.get("/api/releases").json()
    assert [r["at"] for r in found] == sorted((r["at"] for r in found), reverse=True) and len(found) == 4
    first = next(r for r in found if r["id"] == newest)
    assert first["project"]["name"] == "Lager" and first["title"] == "Vollständige Dokumentation" and "content" not in first
    assert {r["id"] for r in found if r["latest"] and r["book"] == "kern"} == {second, newest}
    assert [(r["project"]["name"], r["book"]) for r in member("Anna", auditor=1).get("/api/releases").json()] == [("Shop", "auditor")]
    client.post(f"{other}/remove", json={"name": "Lager"})
    assert newest not in {r["id"] for r in client.get("/api/releases").json()}
