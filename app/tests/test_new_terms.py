"""Neue Begriffe im Eingang und das Begriffsmodell im Release."""
import asyncio
import io
import json
import zipfile

import database as db
import new_terms
from conftest import release, write

TEXT = "Das Delta-Sheet entsteht beim Einlesen. Danach prüft jemand das Delta-Sheet. Der Dackel läuft los."


def run(project):
    asyncio.run(new_terms.look(project.split("/")[-1]))


def terms(client, project):
    return client.get(f"{project}/new-terms").json()["terms"]


def concept(client, project, key, name, **more):
    texts = {"de": {"name": name, "short": "", "also": [], "avoid": more.pop("avoid", []), "note": more.pop("note", "")}}
    assert client.put(f"{project}/concepts/concept/{key}", json={"kind": "komponente", "texts": texts, "rev": 0, **more}).status_code == 200


def answer(*rows):
    return json.dumps({"begriffe": [{"wort": w, "art": "komponente", "erklaerung": note, "synonym_von": same} for w, note, same in rows]})


def test_only_frequent_or_unusual_words():
    prose = {"kern": {"a": "Wir starten den Dienstplan. Dann lädt der Dienstplan. Port kommt vor.", "b": "Hier hilft der Dienstplaner nicht, der Dienstplan schon. LLM_MODEL und LLM_MODEL. Ein Delta-Sheet."}}
    assert [(f["word"], f["special"]) for f in new_terms.collect(prose)] == [("Dienstplan", False), ("LLM_MODEL", True)]
    assert new_terms.stem("Releases") == new_terms.stem("Release")


def test_known_words_are_not_new(client, project, fake_llm):
    write(client, project, "kern-backup", TEXT)
    concept(client, project, "blatt", "Vergleichsblatt", avoid=["Delta-Sheet"])
    run(project)
    assert terms(client, project) == [] and fake_llm.requests == []


def test_the_model_sorts_out_and_ignored_words_stay_away(client, project, fake_llm):
    write(client, project, "kern-backup", TEXT + " Die Web-App und die Web-App.")
    fake_llm.answer = answer(("Delta-Sheet", "Vergleicht zwei Stände.", ""))
    run(project)
    found = terms(client, project)
    assert [(t["word"], t["note"], t["kind"], [p["id"] for p in t["places"]]) for t in found] == [("Delta-Sheet", "Vergleicht zwei Stände.", "komponente", ["kern-backup"])]
    assert client.get(f"{project}/references").json()["inbox"] | {"every": 0} == {"every": 0, "open": 1, "use": True}
    assert client.post(f"{project}/new-terms/ignore", json={"ids": [found[0]["id"]]}).status_code == 200
    asked = len(fake_llm.requests)
    run(project)
    assert terms(client, project) == [] and len(fake_llm.requests) == asked   # auch das Ausgesiebte wird nicht noch einmal gefragt


def test_without_ai_only_unusual_words(client, project, fake_llm):
    fake_llm.status = 500
    for topic in ("kern-backup", "kern-updates"):
        write(client, project, topic, TEXT + " Dann hilft der Dackel, und der Dackel bellt.")
    run(project)
    assert [t["word"] for t in terms(client, project)] == ["Delta-Sheet"]
    fake_llm.status, fake_llm.answer = 200, answer(("Dackel", "Läuft über die Seite.", ""), ("Delta-Sheet", "Vergleich.", ""))
    run(project)   # die KI ist wieder da und holt es nach
    assert [(t["word"], t["note"]) for t in terms(client, project)] == [("Dackel", "Läuft über die Seite."), ("Delta-Sheet", "Vergleich.")]


def test_add_and_join(client, project, fake_llm):
    write(client, project, "kern-backup", TEXT + " Das LLM antwortet, das LLM schreibt.")
    concept(client, project, "sprachmodell", "Sprachmodell")
    fake_llm.answer = answer(("Delta-Sheet", "", ""), ("LLM", "", "Sprachmodell"))
    run(project)
    sheet, model = terms(client, project)
    assert model["same"] == "sprachmodell"
    assert client.post(f"{project}/new-terms/{model['id']}/join", json={"concept": "gibt-es-nicht"}).status_code == 404
    assert client.post(f"{project}/new-terms/{model['id']}/join", json={"concept": "sprachmodell"}).status_code == 200
    assert client.post(f"{project}/new-terms/{sheet['id']}/add", json={"name": "Delta-Sheet", "kind": "komponente", "note": "Vergleich"}).json() == {"id": "delta-sheet"}
    assert client.post(f"{project}/new-terms/{sheet['id']}/add", json={"name": "Delta-Sheet", "kind": "komponente"}).status_code == 404
    found = {c["id"]: c for c in client.get(f"{project}/books/kern/concepts").json()["concepts"]}
    assert found["sprachmodell"]["texts"]["de"]["also"] == ["LLM"] and found["delta-sheet"]["confirmed"]
    assert terms(client, project) == []


def test_only_from_books_one_may_read(client, project, member, fake_llm):
    write(client, project, "auditor-einleitung", "Der GEHEIM-Plan ist da. Ein GEHEIM-Plan bleibt.")
    fake_llm.answer = answer(("GEHEIM-Plan", "x", ""))
    run(project)
    assert len(terms(client, project)) == 1
    anna = member("Anna", kern=3)
    assert terms(anna, project) == [] and anna.get(f"{project}/references").json()["inbox"]["open"] == 0
    hint = terms(client, project)[0]["id"]
    assert anna.post(f"{project}/new-terms/ignore", json={"ids": [hint]}).status_code == 404
    assert member("Bert", kern=2, auditor=3).get(f"{project}/new-terms").status_code == 404


def test_release_freezes_confirmed_concepts_without_internals(client, project, member):
    write(client, project, "auditor-einleitung", "Die Zentrale nutzt den Tresor.")
    concept(client, project, "app", "Zentrale", avoid=["GEHEIMWORT"], note="Steuert alles")
    concept(client, project, "store", "Tresor")
    concept(client, project, "plan", "Zukunft", planned=True)
    concept(client, project, "fremd", "NUR-IM-KERN")
    assert client.put(f"{project}/concepts/link/r", json={"source": "app", "verb": "nutzt", "target": "store", "shared": True, "rev": 0}).status_code == 200
    client.put(f"{project}/books/auditor/concepts/store", json={"show": None, "notes": {"de": "Für Prüfer"}})
    first = release(client, project, "auditor")
    reader = member("Leo", auditor=1)
    frozen = reader.get(f"{project}/releases/{first}").json()["content"]["concepts"]
    assert [c["id"] for c in frozen["concepts"]] == ["app", "store"] and frozen["concepts"][1]["texts"]["de"]["note"] == "Für Prüfer"
    assert frozen["links"] == [{"source": "app", "verb": "nutzt", "target": "store"}]
    assert all(word not in json.dumps(frozen, ensure_ascii=False) for word in ("GEHEIMWORT", "Zukunft", "NUR-IM-KERN", "places"))
    pages = zipfile.ZipFile(io.BytesIO(reader.get(f"{project}/books/auditor/export?release={first}").content))
    page = next(pages.read(n).decode() for n in pages.namelist() if n.endswith("verzeichnisse.md"))
    assert "**Zentrale**: Steuert alles" in page and "nutzt Tresor" in page and "wird genutzt von Zentrale" in page
    # Ändert sich nur das Begriffsmodell, lohnt sich ein neues Release, und es sagt, was neu ist
    client.put(f"{project}/books/auditor/concepts/fremd", json={"show": True, "notes": {}})
    second = release(client, project, "auditor")
    changes = reader.get(f"{project}/releases/{second}").json()["changes"]
    assert changes["concepts"] == {"neu": ["NUR-IM-KERN"], "geaendert": [], "entfallen": []} and changes["list"] == []
    assert reader.get(f"{project}/releases/{first}").json()["content"]["concepts"] == frozen


def test_base_form_and_several_passages():
    prose = {"kern": {"a": "Es gibt drei Stände. Alle Stände bleiben, ein Stand ist neu.", "b": "Feste Stände\nJeder Stand hat eine feste Nummer im Buch."}}
    found, = new_terms.collect(prose)
    assert found["word"] == "Stand" and new_terms.stem("Fragen") == new_terms.stem("Frage")
    for one, many in (("Person", "Personen"), ("Version", "Versionen"), ("Regel", "Regeln"), ("Nutzer", "Nutzern"), ("Recht", "Rechte")):
        assert new_terms.stem(one) == new_terms.stem(many)
    assert found["says"].endswith(".") and len(found["lines"]) == 3


def test_copied_sentence_is_no_explanation(client, project, fake_llm):
    write(client, project, "kern-backup", TEXT)
    fake_llm.answer = answer(("Delta-Sheet", "Danach prüft jemand das Delta-Sheet", ""))
    run(project)
    term, = terms(client, project)
    assert term["note"] == "" and "Delta-Sheet" in term["says"]


def test_a_new_round_judges_open_ones_again(client, project, fake_llm, monkeypatch):
    write(client, project, "kern-backup", TEXT)
    fake_llm.answer = answer(("Delta-Sheet", "Liste der Unterschiede.", ""))
    run(project)
    asked = len(fake_llm.requests)
    run(project)
    assert len(fake_llm.requests) == asked and terms(client, project)[0]["note"] == "Liste der Unterschiede."
    fake_llm.answer = answer(("Delta-Sheet", "Liste aller Unterschiede zum Code.", ""))
    monkeypatch.setattr(new_terms, "ROUND", new_terms.ROUND + 1)
    run(project)
    term, = terms(client, project)
    assert term["note"] == "Liste aller Unterschiede zum Code."


def test_an_open_word_is_judged_again_even_if_its_plural_was_sorted_out(client, project, fake_llm):
    write(client, project, "kern-backup", "Eine Frage-Liste hilft. Jede Frage-Liste endet.")
    old = json.dumps({"says": "", "note": "Alt."})
    with db.write() as c:
        for key, word, status in (("frage-liste", "Frage-Liste", "open"), ("frage-list", "Frage-Listen", "noise")):
            c.execute("INSERT INTO term_hints (id, project, key, word, book, status, judged, data, at) VALUES (?, ?, ?, ?, 'kern', ?, 1, ?, '')", (db.new_id(), project.split("/")[-1], key, word, status, old))
    fake_llm.answer = answer(("Frage-Liste", "Sammlung offener Punkte.", ""))
    run(project)
    assert [(t["word"], t["note"]) for t in terms(client, project)] == [("Frage-Liste", "Sammlung offener Punkte.")]
