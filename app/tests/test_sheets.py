"""Delta-Sheets: Abruf vom Repository, Auswirkung auf die Dokumentation, Entscheidungen, Archiv und Export."""
import asyncio
import io
import sqlite3
import zipfile

import httpx
import pytest
from conftest import make_zip, release, write

import config
import database as db
import sheets

SECRET = "glpat-nur-fuer-tests"
OLD = {"shop/main.py": '"""Startet den Shop."""\nimport os\nPORT = os.getenv("SHOP_LIMIT", "5")\n\n\n@app.get("/api/cart/{cart_id}")\ndef cart():\n    return 1\n',
       "shop/price.py": '"""Rechnet Preise aus."""\n\n\ndef total(items):\n    return sum(items)\n',
       ".env": "SHOP_KEY=ganz-geheim\n", "tests/test_x.py": "def test_x():\n    pass\n"}
NEW = {**OLD, "shop/main.py": OLD["shop/main.py"].replace('"5"', '"9"').replace("cart/{cart_id}", "basket/{cart_id}"),
       "shop/price.py": OLD["shop/price.py"].replace("sum(items)", "round(sum(items), 2)"), "shop/mail.py": '"""Verschickt Mails an Kunden, wenn die Bestellung da ist."""\n'}


class GitLab:
    """Ersetzt den GitLab-Server und die KI."""

    def __init__(self):
        self.sha, self.files, self.seen, self.answer = "a" * 40, OLD, [], '{"aussage": "Preise werden auf zwei Stellen gerundet.", "dokumentation": true}'

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if "/api/v4/" not in path and "/repos/" not in path:
            return httpx.Response(200, json={"choices": [{"message": {"content": self.answer}, "finish_reason": "stop"}]})
        self.seen.append(request)
        if request.headers.get("private-token") != SECRET:
            return httpx.Response(404)
        if "/archive.zip" in path:
            return httpx.Response(200, content=make_zip({f"shop-{self.sha}/{k}": v for k, v in self.files.items()}))
        if path.endswith("/compare"):
            return httpx.Response(200, json={"commits": [{"id": self.sha, "message": "Preise runden\n\nmehr"}]})
        return httpx.Response(200, json={"id": self.sha, "message": "Erster Stand"})


@pytest.fixture
def lab(monkeypatch):
    fake, original = GitLab(), httpx.AsyncClient

    class Client(original):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **{**kwargs, "transport": httpx.MockTransport(fake.handle)})
    monkeypatch.setattr(httpx, "AsyncClient", Client)
    return fake


@pytest.fixture
def shop(client, lab):
    """Verbundenes Projekt, noch ohne Abruf."""
    project = f"/api/projects/{client.post('/api/projects', data={'name': 'Shop'}).json()['id']}"
    body = {"url": "https://gitlab.test/team/shop.git", "branch": "main", "token": SECRET}
    assert client.put(f"{project}/repo", json=body).status_code == 200
    return project


def fetch(client, project):
    answer = client.post(f"{project}/repo/fetch")
    assert answer.status_code == 200, answer.text
    return answer.json()["sheet"]


def sheet(client, project, id):
    """Blatt, nachdem die KI alles geprüft hat. Im Testclient lebt eine Hintergrundaufgabe nur so lange wie der Aufruf."""
    asyncio.run(sheets._explain(project.split("/")[-1]))
    return client.get(f"{project}/sheets/{id}").json()


def row(found, title):
    return next(r for r in found["rows"] if title in r["title"])


def test_the_token_stays_on_the_server(client, shop, lab, member, project):
    assert SECRET not in client.get(f"{shop}/sheets").text and client.get(f"{shop}/sheets").json()["repo"]["token"] is True
    assert client.put(f"{shop}/repo", json={"url": "https://anderer.test/team/shop", "branch": "main"}).status_code == 400   # nicht an einen fremden Server mitnehmen
    assert client.put(f"{shop}/repo", json={"url": "https://gitlab.test/team/shop", "branch": "main"}).status_code == 200
    fetch(client, shop)
    assert lab.seen[0].url.raw_path.startswith(b"/api/v4/projects/team%2Fshop/repository/commits/main")
    for url in ("https://a:b@gitlab.test/x/y", "file:///etc/passwd", "https://gitlab.test/nur-gruppe"):
        assert client.put(f"{shop}/repo", json={"url": url, "token": "x"}).status_code == 400
    writer = member("Lea", kern=3)
    assert writer.put(f"{project}/repo", json={"url": "https://gitlab.test/a/b"}).status_code == 403
    assert client.delete(f"{shop}/repo").status_code == 200 and client.post(f"{shop}/repo/fetch").status_code == 404


def test_only_allowed_servers(client, shop, monkeypatch):
    monkeypatch.setattr(config, "REPO_HOSTS", ["gitlab.test"])
    assert client.put(f"{shop}/repo", json={"url": "http://169.254.169.254/a/b", "token": "x"}).status_code == 400


def test_a_redirect_never_gets_the_token(client, shop, lab, monkeypatch):
    seen, plain = [], lab.handle

    def handle(request):
        seen.append((request.url.host, request.headers.get("private-token")))
        if request.url.host == "speicher.test":
            return httpx.Response(200, content=make_zip({f"shop/{k}": v for k, v in OLD.items()}))
        return httpx.Response(302, headers={"location": "https://speicher.test/x.zip"}) if "/archive.zip" in request.url.path else plain(request)
    monkeypatch.setattr(lab, "handle", handle)
    fetch(client, shop)
    assert ("speicher.test", None) in seen and ("speicher.test", SECRET) not in seen


def test_first_fetch_compares_everything(client, shop, lab):
    write(client, shop, "kern-configuration", "`SHOP_LIMIT` begrenzt den Warenkorb auf 5. Früher gab es `SHOP_OLD_NAME`.")
    found = sheet(client, shop, fetch(client, shop)["id"])
    assert found["first"] and row(found, "SHOP_LIMIT")["state"] == "done" and row(found, "SHOP_LIMIT")["found"]["id"] == "kern-configuration"
    endpoint = row(found, "GET /api/cart/{cart_id}")
    assert endpoint["state"] == "open" and endpoint["where"]["nr"] and not endpoint["found"]
    assert row(found, "SHOP_OLD_NAME")["change"] == "stale"
    assert row(found, "price.py")["where"] is None                        # passt zu keinem Kapitel
    assert "ganz-geheim" not in str(found) and "SHOP_KEY" not in str(found)
    assert client.post(f"{shop}/repo/fetch").json() == {"sheet": None, "same": True}


def test_changes_since_the_last_fetch(client, shop, lab):
    write(client, shop, "kern-configuration", "`SHOP_LIMIT` begrenzt den Warenkorb, Standard 5.")
    write(client, shop, "kern-schnittstellen", "`GET /api/cart/{id}` liefert den Warenkorb.")
    first = fetch(client, shop)["id"]
    lab.sha, lab.files = "b" * 40, NEW
    here = f"{shop}/sheets/{fetch(client, shop)['id']}"
    found = sheet(client, shop, here.rsplit("/", 1)[1])
    assert found["before"] == "a" * 10 and found["commits"][0]["title"] == "Preise runden" and not found["first"]
    limit, code = row(found, "SHOP_LIMIT"), row(found, "Geändert in shop/price.py")
    assert limit["state"] == "open" and limit["spots"][0]["suggestion"] == "`SHOP_LIMIT` begrenzt den Warenkorb, Standard 9."
    assert row(found, "/api/cart/{cart_id}` entfällt")["spots"][0]["where"]["title"] and "round" in code["detail"]
    assert code["says"] == "Preise werden auf zwei Stellen gerundet." and code["state"] == "open"

    # Übernehmen: alten Wert tauschen, Absatz schreiben, ablehnen nur mit Grund
    assert client.post(f"{here}/rows/{limit['id']}/replace", json={"index": 0, "text": limit["spots"][0]["suggestion"]}).status_code == 200
    assert client.post(f"{here}/rows/{code['id']}/write", json={"topic": "kern-komponenten", "text": code["says"]}).status_code == 200
    now = sheet(client, shop, found["id"])
    assert row(now, "SHOP_LIMIT")["state"] == "done" and row(now, "price.py")["found"]["id"] == "kern-komponenten"
    left = [r["id"] for r in now["rows"] if r["state"] == "open"]
    assert client.post(f"{here}/decide", json={"rows": left, "status": "ignored"}).status_code == 409
    assert client.post(f"{here}/close").status_code == 409                # noch nicht alles entschieden
    client.post(f"{here}/decide", json={"rows": left, "status": "ignored", "reason": "Kommt mit dem nächsten Release"})
    assert client.post(f"{here}/close").status_code == 200

    # Archiv: unveränderlich, auch wenn sich der Text danach ändert
    write(client, shop, "kern-komponenten", "Alles anders.", rev=1)
    number = client.get(shop).json()
    release(client, shop)
    kept = client.get(here).json()
    assert row(kept, "price.py")["state"] == "done" and kept["release"] == 1 and kept["counts"]["open"] == 0 and kept["closer"] == "Chefin" and number
    assert client.post(f"{here}/decide", json={"rows": left, "status": "open"}).status_code == 409
    with pytest.raises(sqlite3.IntegrityError), db.write() as c:
        c.execute("UPDATE sheet_rows SET reason = 'x' WHERE sheet = ?", (found["id"],))
    assert {s["n"]: bool(s["closed"]) for s in client.get(f"{shop}/sheets").json()["sheets"]} == {1: False, 2: True}
    assert row(sheet(client, shop, first), "Einstellung `SHOP_LIMIT`")["state"] in ("done", "later")
    assert "price.py" not in client.get(f"{shop}/books/kern/export").text


def test_an_open_row_moves_to_the_newer_sheet(client, shop, lab):
    first = fetch(client, shop)["id"]
    lab.sha, lab.files = "b" * 40, NEW
    fetch(client, shop)
    assert row(sheet(client, shop, first), "SHOP_LIMIT")["state"] == "later"
    assert row(sheet(client, shop, first), "main.py")["state"] == "open"   # unverändert offen


def test_a_new_row_for_an_existing_table(client, shop, lab):
    table = {"caption": "Schnittstellen", "head": 1, "wide": False, "widths": [], "at": None, "rows": [[{"t": "Endpunkt"}, {"t": "Zweck"}], [{"t": "GET /api/a", "m": 1}, {"t": "A"}], [{"t": "GET /api/b", "m": 1}, {"t": "B"}]]}
    assert write(client, shop, "kern-schnittstellen", "", tables=[table]).status_code == 200
    lab.files = {"a.py": '"""Alles hier drin, was die Schnittstelle kann."""\n' + "".join(f'@app.get("/api/{x}")\ndef {x}(): pass\n' for x in "abc")}
    found = sheet(client, shop, fetch(client, shop)["id"])
    assert row(found, "GET /api/a")["state"] == "done" and row(found, "GET /api/c")["slot"]["cells"] == ["GET /api/c", ""]
    way = f"{shop}/sheets/{found['id']}/rows/{row(found, 'GET /api/c')['id']}/write"
    assert client.post(way, json={"topic": "kern-schnittstellen", "cells": ["GET /api/c", "Liefert C"]}).status_code == 200
    assert row(sheet(client, shop, found["id"]), "GET /api/c")["state"] == "done"
    assert client.get(shop).json()["books"][0] and "Liefert C" in client.get(shop).text


def test_only_editors_of_the_core_book(client, shop, lab, member, project):
    data = make_zip({f"shop/{k}": v for k, v in NEW.items()})
    done = client.put(f"{project}/source", files={"files": ("neu.zip", data)}).json()["sheet"]
    assert done["n"] == 2                                                 # Blatt 1 entstand beim Anlegen mit Code
    reader, editor = member("Kim", kern=2, auditor=3), member("Lea", kern=3)
    for path in ("sheets", f"sheets/{done['id']}", f"sheets/{done['id']}/excel"):
        assert reader.get(f"{project}/{path}").status_code == 404
    assert reader.post(f"{project}/repo/fetch").status_code == 404
    book = zipfile.ZipFile(io.BytesIO(editor.get(f"{project}/sheets/{done['id']}/excel").content))
    text = book.read("xl/worksheets/sheet1.xml").decode()
    assert "Passt zu keinem Kapitel" in text and "SHOP_LIMIT" in text and "<f>" not in text


def test_the_ai_may_fail(client, shop, lab):
    fetch(client, shop)
    lab.sha, lab.files, lab.answer = "b" * 40, NEW, "keine Ahnung"
    id = fetch(client, shop)["id"]
    found = sheet(client, shop, id)
    assert row(found, "price.py")["search"] == "failed" and row(found, "SHOP_LIMIT")["search"] == "done"
    lab.answer = '{"aussage": "Nur umgebaut.", "dokumentation": false}'
    client.post(f"{shop}/sheets/{id}/again")
    assert "keine Auswirkung" in row(sheet(client, shop, id), "price.py")["note"]
