"""Begriffsmodell: Einlesen als Vorschlag, Bestätigen, Sicht je Buch."""
import json

from conftest import write


def both(de: str, en: str, **more) -> dict:
    return {"de": {"name": de, **more}, "en": {"name": en}}


def model(**more) -> dict:
    return {"format": "docsi-begriffsmodell", "version": 1, "projekt": "docsi-F14", "sprachen": ["de", "en"],
            "arten": [{"id": "daten", "texte": both("Daten", "Data")}],
            "beziehungsarten": [{"id": "nutzt", "texte": {"de": {"name": "nutzt", "umkehrung": "wird genutzt von"}, "en": {"name": "uses"}}}],
            "begriffe": [
                {"id": "release", "art": "daten", "texte": both("Release", "Release", kurz="REL", erklaerung="Eingefrorener Stand", vermeiden=["Freeze"], erklaerung_je_buch={"auditor": "Prüfbarer Stand"}),
                 "bestaetigt": True, "fundstellen": [{"quelle": "doku", "abschnitt": "kern-installation", "zitat": "Ein Release"}, {"quelle": "code", "datei": "app/books.py", "zeile": 3, "zitat": "x"}]},
                {"id": "schluessel", "art": "daten", "status": "geplant", "texte": both("Schlüssel", "Key")}],
            "beziehungen": [{"id": "r1", "von": "release", "art": "nutzt", "nach": "schluessel", "fundstellen": [{"quelle": "doku", "abschnitt": "kern-installation", "zitat": "y"}]}], **more}


def load(client, project, data):
    return client.post(f"{project}/concepts/file", files={"file": ("m.json", json.dumps(data).encode())})


def view(client, project, book="kern"):
    return client.get(f"{project}/books/{book}/concepts").json()


def test_a_file_is_only_a_suggestion(client, project, member):
    assert load(client, project, model()).json() == {"new": 5, "changed": 0, "same": 0, "kept": 0}
    now = view(client, project)
    assert [c["confirmed"] for c in now["concepts"]] == [False, False] and now["concepts"][1]["planned"]
    reader = member("Lea", kern=2)
    assert view(reader, project)["concepts"] == []                               # Vorschläge sieht nur, wer das Hauptbuch pflegt
    assert reader.post(f"{project}/concepts/confirm", json={"concepts": ["release"]}).status_code == 404
    client.post(f"{project}/concepts/confirm", json={"concepts": ["release", "schluessel"], "links": ["r1"]})
    assert len(view(reader, project)["links"]) == 1


def test_loading_again_keeps_what_people_did(client, project):
    load(client, project, model())
    client.post(f"{project}/concepts/confirm", json={"concepts": ["release"]})
    again = model()
    for item in again["begriffe"]:
        item["texte"]["de"]["erklaerung"] = "Neu"
    assert load(client, project, again).json() == {"new": 0, "changed": 1, "same": 3, "kept": 1}
    assert [c["texts"]["de"]["note"] for c in view(client, project)["concepts"]] == ["Eingefrorener Stand", "Neu"]


def test_other_books_show_only_their_concepts(client, project, member):
    load(client, project, model())
    client.post(f"{project}/concepts/confirm", json={"concepts": ["release", "schluessel"], "links": ["r1"]})
    auditor = member("Kim", auditor=3)
    assert view(auditor, project, "auditor") | {"kinds": 0, "verbs": 0, "languages": 0} == {
        "concepts": [], "hidden": [], "links": [], "can": {"model": False, "book": True}, "kinds": 0, "verbs": 0, "languages": 0}
    topic = client.get(project).json()["books"][1]["chapters"][0]["id"]
    write(client, project, topic, "Alle Releases und alle Schlüssel.")
    now = view(auditor, project, "auditor")
    assert [c["id"] for c in now["concepts"]] == ["release", "schluessel"]
    assert now["concepts"][0]["notes"] == {"de": "Prüfbarer Stand"} and now["concepts"][0]["places"] == [] and now["links"] == []   # belegt nur im Hauptbuch
    assert "kern-installation" not in json.dumps(now)
    assert auditor.get(f"{project}/books/kern/concepts").status_code == 404
    here = f"{project}/books/auditor/concepts/release"
    assert auditor.put(here, json={"show": False, "notes": {"de": "Anders"}}).status_code == 200
    now = view(auditor, project, "auditor")
    assert [c["id"] for c in now["concepts"]] == ["schluessel"] and [c["id"] for c in now["hidden"]] == ["release"]
    link = view(client, project)["links"][0]
    body = {k: link[k] for k in ("source", "verb", "target", "note", "planned", "rev")} | {"shared": True}
    assert client.put(f"{project}/concepts/link/r1", json=body).status_code == 200
    auditor.put(here, json={"show": None, "notes": {}})
    assert len(view(auditor, project, "auditor")["links"]) == 1


def test_editing(client, project):
    texts = {"de": {"name": "Buch", "short": "", "also": [], "avoid": ["Handbuch"], "note": ""}}
    path = f"{project}/concepts/concept/buch"
    assert client.put(path, json={"kind": "gibt-es-nicht", "texts": texts, "rev": 0}).status_code == 409
    assert client.put(path, json={"kind": "daten", "texts": {"en": texts["de"]}, "rev": 0}).status_code == 422   # Hauptsprache fehlt
    assert client.put(path, json={"kind": "daten", "texts": texts, "rev": 0}).json() == {"rev": 1}
    assert client.put(path, json={"kind": "daten", "texts": texts, "rev": 0}).status_code == 409
    assert view(client, project)["concepts"][0]["confirmed"]
    assert client.delete(f"{project}/concepts/kind/daten").status_code == 409                                     # noch verwendet
    assert client.put(f"{project}/concepts/link/l1", json={"source": "buch", "verb": "nutzt", "target": "buch", "rev": 0}).status_code == 200
    assert client.delete(path).status_code == 200 and view(client, project)["links"] == []
    assert client.delete(f"{project}/concepts/kind/daten").status_code == 200


def test_confirmed_concepts_reach_the_writing_help(client, project):
    load(client, project, model())
    write(client, project, "kern-installation", "Ein REL ist fertig.")
    assert client.get(project).json()["books"][0]["abbr"] == []
    client.post(f"{project}/concepts/confirm", json={"concepts": ["release"]})
    assert client.get(project).json()["books"][0]["abbr"] == [{"short": "REL", "long": "Release", "note": "Eingefrorener Stand"}]


def test_broken_files_change_nothing(client, project):
    wrong = model()
    wrong["beziehungen"][0]["nach"] = "fehlt"
    assert load(client, project, wrong).status_code == 409
    assert load(client, project, model(begriffe=model()["begriffe"] * 2)).status_code == 400
    assert load(client, project, {"format": "anderes"}).status_code == 400
    assert view(client, project)["concepts"] == []
