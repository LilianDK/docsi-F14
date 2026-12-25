"""Eigener Aufbau eines Buchs: ändern, herausnehmen, wieder aufnehmen."""
from conftest import release, write

import code_facts
import inbox

OWN = "a0123456789abcdef"


def book(client, project, key="kern"):
    return next(b for b in client.get(project).json()["books"] if b["id"] == key)


def tree(client, project, key="kern"):
    return [{"id": c["id"], "type": c["type"], "sections": [{"id": s["id"], "type": s["type"]} for s in c.get("sections", [])]} for c in book(client, project, key)["chapters"]]


def save(client, project, new, key="kern", rev=None):
    return client.put(f"{project}/books/{key}/outline", json={"tree": new, "rev": book(client, project, key)["outline"]["rev"] if rev is None else rev})


def test_same_outline_changes_no_release(client, project):
    write(client, project, "kern-backup", "Text")
    release(client, project)
    assert save(client, project, tree(client, project)).status_code == 200
    assert book(client, project)["changed"] is False


def test_add_move_remove_and_take_back(client, project):
    write(client, project, "kern-backup", "Jede Nacht.")
    release(client, project)
    now = tree(client, project)
    operations = next(c for c in now if c["id"] == "kern-operations")
    backup = next(s for s in operations["sections"] if s["id"] == "kern-backup")
    operations["sections"].remove(backup)
    new = [{**backup, "sections": [{"id": OWN, "type": "task", "title": "Zurückspielen"}]}, *[c for c in now if c["id"] != "kern-troubleshooting"]]
    said = save(client, project, new).json()
    assert {t["id"] for t in said["out"]} == {"kern-troubleshooting", "kern-fehlerdiagnose", "kern-fehlermeldungen", "kern-problemloesung"}
    write(client, project, OWN, "So geht es.")
    first = book(client, project)["chapters"][0]
    assert (first["id"], first["sections"][0]["title"]) == ("kern-backup", "Zurückspielen")
    kinds = {e["id"]: e["kinds"] for e in client.get(f"{project}/books/kern/changes").json()["changes"]["list"]}
    assert kinds["kern-backup"] == ["verschoben"] and kinds[OWN] == ["neu"] and kinds["kern-troubleshooting"] == ["entfallen"]
    # Herausgenommen: Text bleibt, ist aber weder lesbar noch änderbar, bis der Abschnitt wieder im Buch steht
    without = [{**new[0], "sections": []}, *new[1:]]
    out = {t["id"]: t for t in save(client, project, without).json()["out"]}
    assert out[OWN]["written"] and out[OWN]["parent"] == "kern-backup" and OWN not in client.get(project).json()["edits"]
    assert client.put(f"{project}/topics/{OWN}", json={"title": "", "text": "x", "rev": 1}).status_code == 404
    save(client, project, new)
    assert client.get(project).json()["edits"][OWN]["text"] == "So geht es."


def test_empty_own_section_vanishes(client, project):
    now = tree(client, project)
    save(client, project, [*now, {"id": OWN, "type": "concept", "title": "Neu", "sections": []}])
    assert save(client, project, now).json()["out"] == []


def test_refused(client, project, member):
    now = tree(client, project)
    assert save(client, project, now, rev=7).status_code == 409
    assert save(client, project, []).status_code == 409
    assert save(client, project, [*now, now[0]]).status_code == 409
    assert save(client, project, [*now, {"id": "auditor-faq", "type": "concept"}]).status_code == 404
    assert save(client, project, [*now, {"id": "quatsch", "type": "concept"}]).status_code == 404
    assert save(client, project, [{**now[0], "type": "roman"}]).status_code == 422
    assert client.put(f"{project}/books/kern/outline", json={"tree": now, "rev": 0}).status_code == 200
    reader = member("Lesend", kern=2)
    assert reader.put(f"{project}/books/kern/outline", json={"tree": now, "rev": 1}).status_code == 404
    assert "outline" not in book(reader, project)
    # Eine Kennung gibt es im Projekt nur einmal
    assert save(client, project, [*now, {"id": OWN, "type": "concept"}]).status_code == 200
    assert save(client, project, [*tree(client, project, "auditor"), {"id": OWN, "type": "concept"}], "auditor").status_code == 404


def test_changed_type_is_named(client, project):
    release(client, project)
    now = tree(client, project)
    now[2]["type"] = "concept"
    save(client, project, now)
    entry, = client.get(f"{project}/books/kern/changes").json()["changes"]["list"]
    assert entry["lines"] == [[{"op": "", "t": "Die Art des Abschnitts wurde geändert."}]]


def test_everything_else_copes_with_a_short_book(client, project):
    """Eingang, Delta-Sheets und Begriffsmodell nennen feste Abschnitte. Fehlen sie, darf nichts abbrechen."""
    assert {*code_facts.TARGETS.values(), *inbox.TARGETS.values()}
    save(client, project, [{"id": "kern-backup", "type": "task", "sections": []}])
    for path in ("inbox", "references", "new-terms", "books/kern/concepts", "books/kern/export", "sheets"):
        assert client.get(f"{project}/{path}").status_code == 200, path
    release(client, project)


def test_extra_chapters(client, project):
    """Konzepte und Produktangaben kommen nur auf Wunsch ins Buch. Unbenutzt herausgenommen stehen sie wieder als Vorlage da."""
    before = book(client, project)
    chapters = {t["id"]: t for t in before["outline"]["extras"]}
    assert set(chapters) == {"kern-konzepte", "kern-sbom", "kern-produktangaben"} and before["outline"]["out"] == []
    now, new = tree(client, project), chapters["kern-konzepte"]
    said = save(client, project, [*now, {k: new[k] for k in ("id", "type", "sections")}]).json()
    assert [t["id"] for t in said["extras"]] == ["kern-sbom", "kern-produktangaben"] and said["out"] == []
    deletion = next(s for s in book(client, project)["chapters"][-1]["sections"] if s["id"] == "kern-konzept-loeschung")
    assert deletion["insert"]["table"]["rows"][0][2] == {"t": "Frist"}
    write(client, project, "kern-konzept-loeschung", "Nach 30 Tagen.")
    said = save(client, project, now).json()
    assert [t["id"] for t in said["out"]] == ["kern-konzept-loeschung"] and len(said["extras"]) == 3
    # Gehört in kein anderes Buch
    assert save(client, project, [*tree(client, project, "auditor"), {"id": "kern-konzepte", "type": "concept"}], "auditor").status_code == 404
