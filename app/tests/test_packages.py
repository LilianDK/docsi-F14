"""Projekte als Datei sichern und einlesen, und mitgelieferte Projekte beim Start."""
import io
import json
import zipfile

import database as db
import packages
from conftest import release, write

PNG = b"\x89PNG\r\n\x1a\n" + bytes(20)


def full(client, project):
    image = client.post(f"{project}/books/endnutzer/images", files={"file": ("a.png", PNG)}).json()["id"]
    write(client, project, "kern-installation", "Starten.", title="Einrichten")
    write(client, project, "endnutzer-einleitung", f"Siehe [Anleitung](#endnutzer-anleitungen).\n\n```bild\ndatei: {image}\ntitel: Bild\nbeschreibung: B\n```",
          tables=[{"caption": "T", "head": 1, "widths": [], "wide": False, "rows": [[{"t": "A"}], [{"t": "[x](#endnutzer-faq)"}]]}])
    client.put(f"{project}/books/endnutzer/cover", json={"settings": {"subtitle": "Unter"}, "rev": 0})
    client.post(f"{project}/comments", json={"id": "c" * 32, "topic": "kern-installation", "text": "GEHEIMER KOMMENTAR"})
    return image


def get(client, project) -> bytes:
    return client.get(f"{project}/package").content


def test_round_trip(client, project):
    image = full(client, project)
    data = get(client, project)
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    assert f"bilder/endnutzer/{image}.png" in names and "texte/kern-installation.md" in names
    assert not any(b"GEHEIMER" in zipfile.ZipFile(io.BytesIO(data)).read(n) for n in names)
    new = "/api/projects/" + client.post("/api/packages", files={"file": ("a.zip", data)}).json()["id"]
    a, b = client.get(project).json(), client.get(new).json()
    assert new != project and a["name"] == b["name"] and not b["comments"] and not b["releases"]
    assert {k: (v["title"], v["text"], v["tables"]) for k, v in a["edits"].items()} == {k: (v["title"], v["text"], v["tables"]) for k, v in b["edits"].items()}
    assert client.get(f"{new}/books/endnutzer/images/{image}").content == PNG
    assert get(client, new) == data or json.loads(zipfile.ZipFile(io.BytesIO(get(client, new))).read("projekt.json")) == json.loads(zipfile.ZipFile(io.BytesIO(data)).read("projekt.json"))


def test_other_audience_id_is_translated(client, project):
    full(client, project)
    data = get(client, project)
    client.delete("/api/audiences/endnutzer")
    with db.write() as c:   # so heißt die Zielgruppe in der anderen docsi
        c.execute("UPDATE audiences SET id = 'u00000000000000aa', removed = 0 WHERE id = 'endnutzer'")
    new = client.post("/api/packages", files={"file": ("a.zip", data)}).json()["id"]
    edit = client.get(f"/api/projects/{new}").json()["edits"]["u00000000000000aa-einleitung"]
    assert "(#u00000000000000aa-anleitungen)" in edit["text"] and edit["tables"][0]["rows"][1][0]["t"] == "[x](#u00000000000000aa-faq)"


def test_broken_files_leave_nothing_behind(client, project, member):
    full(client, project)
    files = {n: zipfile.ZipFile(io.BytesIO(get(client, project))).read(n) for n in zipfile.ZipFile(io.BytesIO(get(client, project))).namelist()}
    head = json.loads(files["projekt.json"])
    before = len(client.get("/api/projects").json())
    bad = [{}, {**files, "projekt.json": b"{"}, {**files, "projekt.json": json.dumps({**head, "format": 2}).encode()},
           {**files, "bilder/endnutzer/" + "a" * 32 + ".png": b"kein Bild"}, {**files, "texte/kern-installation.md": b"\xff\xfe"},
           {**files, "projekt.json": json.dumps({**head, "books": {**head["books"], "kern": {"cover": {"title": "x" * 999}}}}).encode()},
           {**files, "projekt.json": json.dumps({**head, "books": {**head["books"], "kern": {"outline": {"tree": [{"id": "kern-x", "type": "script"}]}}}}).encode()}]
    for b in bad:
        assert client.post("/api/packages", files={"file": ("a.zip", packages.as_zip(b))}).status_code == 400
    assert client.post("/api/packages", files={"file": ("a.zip", b"nichts")}).status_code == 400
    assert len(client.get("/api/projects").json()) == before


def test_supplied_projects_come_once_and_never_overwrite(client, project, tmp_path, monkeypatch):
    full(client, project)
    with db.read() as c:
        files = packages.export(c, project.rsplit("/", 1)[1])
        name = c.execute("SELECT name FROM projects").fetchone()[0]
    monkeypatch.setattr(packages, "FOLDER", tmp_path / "projekte")

    def lay(folder, title):
        head = {**json.loads(files["projekt.json"]), "name": title}
        for path, data in {**files, "projekt.json": json.dumps(head).encode()}.items():
            (tmp_path / "projekte" / folder / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / "projekte" / folder / path).write_bytes(data)
    lay("vorhanden", name.upper())
    lay("neu", "Neu dabei")
    (tmp_path / "projekte/kaputt").mkdir()
    (tmp_path / "projekte/kaputt/projekt.json").write_text("{")
    packages.supply()
    found = client.get("/api/projects").json()
    assert sorted(p["name"] for p in found) == sorted([name, "Neu dabei"])
    new = next(p for p in found if p["name"] == "Neu dabei")
    state = client.get(f"/api/projects/{new['id']}").json()
    assert {r["book"]: r["n"] for r in state["releases"]} == {"kern": 1, "endnutzer": 1}
    write(client, f"/api/projects/{new['id']}", "kern-installation", "Hier geändert.", rev=1)
    packages.supply()
    assert client.get(f"/api/projects/{new['id']}").json()["edits"]["kern-installation"]["text"] == "Hier geändert."
    # Gelöschtes kommt nicht zurück
    client.post(f"/api/projects/{new['id']}/remove", json={"name": "Neu dabei"})
    client.post(f"/api/trash/{new['id']}/erase", json={"name": "Neu dabei"})
    packages.supply()
    assert len(client.get("/api/projects").json()) == 1


def test_only_admins(client, project, member):
    other = member("Eva", kern=3)
    assert other.get(f"{project}/package").status_code == 403
    assert other.post("/api/packages", files={"file": ("a.zip", b"x")}).status_code == 403
