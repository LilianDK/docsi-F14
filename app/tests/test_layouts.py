"""One-Pager und Produktblatt: Gliederung, Layout, Vorlagen und was ein Release davon festhält."""
import json
import re
from pathlib import Path

import book_template
import database as db
import layouts
import translate
from api.layouts import Block, Layout
from conftest import release, write

PNG = b"\x89PNG\r\n\x1a\n" + bytes(20)
APP = Path(layouts.__file__).parent


def flyer(client, form="onepager", key="u0123456789abcdef") -> str:
    assert client.put(f"/api/audiences/{key}", json={"name": "Interessenten", "description": "Wenig Zeit", "form": form}).status_code == 200
    return key


def book(client, project, key):
    return next(b for b in client.get(project).json()["books"] if b["id"] == key)


def test_own_outline_and_first_layout(client, project):
    key = flyer(client)
    found = book(client, project, key)
    assert found["title"] == "One-Pager für Interessenten"
    assert [c["title"] for c in found["chapters"]] == ["Kernaussage", "Das Problem", "Die Lösung", "Ihre Vorteile", "So sieht es aus", "Belege", "Eckdaten", "Nächster Schritt"]
    sources = {b["source"] for b in found["layout"]["settings"]["blocks"]} - {""}
    assert found["layout"]["limit"] == 1 and sources == {c["id"] for c in found["chapters"]}
    assert book(client, project, "auditor")["layout"] is None and book(client, project, "kern")["layout"] is None
    # Wechsel der Gliederung behält die Texte, auch nach eigenem Aufbau
    write(client, project, f"{key}-problem", "Zu viel Arbeit.")
    tree = [{"id": f"{key}-problem", "type": "concept", "title": ""}]
    assert client.put(f"{project}/books/{key}/outline", json={"tree": tree, "rev": 0}).status_code == 200
    flyer(client, "")
    assert len(book(client, project, key)["chapters"]) == len(book_template.USER_CHAPTERS)
    flyer(client, "sheet")
    assert [c["id"] for c in book(client, project, key)["chapters"]] == [f"{key}-problem"]
    assert client.get(project).json()["edits"][f"{key}-problem"]["text"] == "Zu viel Arbeit."


def test_every_template_is_valid_and_fits_its_outline():
    for t in layouts.TEMPLATES.values():
        Layout(**{**t["settings"], "blocks": [{**b, "source": b["source"][1:]} for b in t["settings"]["blocks"]]})
        known = {k for form in book_template.FORMS.values() for k, *_ in form}
        assert {b["source"][1:] for b in t["settings"]["blocks"] if b["source"]} <= known
    assert set(layouts.FIRST) == set(layouts.LIMIT) == set(book_template.FORMS) == set(book_template.TITLES)


def test_defaults_are_the_same_in_the_browser():
    code = (APP / "static/js/layout.js").read_text(encoding="utf-8")
    page, block = (json.loads(re.search(rf"^  {name}: (\{{.*?\}}),$", code, re.M)[1]) for name in ("DEFAULTS", "BLOCK"))
    assert page == {k: v for k, v in Layout(blocks=[]).model_dump().items() if k != "blocks"}
    assert block == {k: v for k, v in Block(id="a", kind="text").model_dump().items() if k not in ("id", "kind")}
    fields = re.search(r"layouts: (\[.*?\])", (APP / "static/js/store.js").read_text(encoding="utf-8"))[1]
    assert set(json.loads(fields)) == set(Layout.model_fields)


def test_save_and_refuse(client, project, member):
    key = flyer(client)
    url = f"{project}/books/{key}/layout"
    good = {"size": "A5", "accent": "#123456", "blocks": [{"id": "a", "kind": "text", "text": "Hallo"}]}
    assert client.put(url, json={"settings": good, "rev": 0}).json()["settings"] == good
    assert client.put(url, json={"settings": good, "rev": 0}).status_code == 409
    for bad in ({"accent": "red"}, {"accent": "#12345g"}, {"columns": 13}, {"html": "<b>"}, {"blocks": [{"id": "a", "kind": "script"}]},
                {"blocks": [{"id": "a", "kind": "text", "style": "x"}]}, {"blocks": [{"id": "a\"", "kind": "text"}]}, {"blocks": [{"id": f"a{i}", "kind": "text"} for i in range(41)]}):
        assert client.put(url, json={"settings": {"blocks": [], **bad}, "rev": 1}).status_code == 422, bad
    assert client.put(url, json={"settings": {"blocks": [good["blocks"][0]] * 2}, "rev": 1}).status_code == 409
    assert client.put(url, json={"settings": {"blocks": [], "logo": "f" * 32}, "rev": 1}).status_code == 404
    assert client.put(f"{project}/books/kern/layout", json={"settings": good, "rev": 0}).status_code == 404


def test_templates_carry_no_texts_or_pictures(client, project):
    key = flyer(client)
    url = f"{project}/books/{key}"
    image = client.post(f"{url}/images", files={"file": ("a.png", PNG)}).json()["id"]
    own = {"columns": 4, "footer": "Geheim GmbH", "logo": image, "blocks": [{"id": "a", "kind": "text", "text": "Geheim", "tone": "tint"}, {"id": "b", "kind": "text", "source": f"{key}-problem"},
                                                                          {"id": "c", "kind": "picture", "image": image, "alt": "Geheim"}]}
    assert client.put(f"{url}/layout", json={"settings": own, "rev": 0}).status_code == 200
    saved = client.post(f"{url}/layout-templates", json={"name": "Haus"}).json()
    assert [t["id"] for t in saved[:3]] == list(layouts.TEMPLATES) and saved[3]["own"]
    with db.read() as c:
        kept = c.execute("SELECT settings FROM layout_templates").fetchone()[0]
    assert "Geheim" not in kept and image not in kept and key not in kept
    # In einem anderen Buch zeigt sie auf dessen Abschnitte
    other = flyer(client, "sheet", "u" + "a" * 16)
    there = client.get(f"{project}/books/{other}/layout-templates").json()[3]["settings"]
    assert there["columns"] == 4 and there["blocks"][1]["source"] == f"{other}-problem"
    assert client.delete(f"/api/layout-templates/{saved[3]['id']}").status_code == 200
    assert client.delete(f"/api/layout-templates/{saved[3]['id']}").status_code == 404


def test_release_keeps_layout_and_colors(client, project):
    key = flyer(client)
    url = f"{project}/books/{key}"
    image = client.post(f"{url}/images", files={"file": ("a.png", PNG)}).json()["id"]
    write(client, project, f"{key}-problem", "Zu viel Arbeit.")
    look = {"background": image, "blocks": [{"id": "a", "kind": "text", "source": f"{key}-problem"}]}
    client.put(f"{url}/layout", json={"settings": look, "rev": 0})
    first = client.get(f"{project}/releases/{release(client, project, key, brand={'name': 'Haus', 'colors': {'accent': '#123456'}})}").json()
    assert first["content"]["layout"] == {**look, "limit": 1, "product": first["content"]["layout"]["product"]} and first["look"]["colors"] == {"accent": "#123456"}
    with db.read() as c:
        assert c.execute("SELECT released FROM images WHERE id = ?", (image,)).fetchone()[0] == 1
    assert not book(client, project, key)["changed"]
    client.put(f"{url}/layout", json={"settings": {"blocks": look["blocks"], "gap": 9}, "rev": 1})
    assert book(client, project, key)["changed"]
    second = client.get(f"{project}/releases/{release(client, project, key)}").json()
    assert second["changes"]["layout"] and not second["changes"]["cover"] and not second["changes"]["list"]
    assert client.get(f"{project}/releases/{first['id']}").json()["content"]["layout"]["background"] == image
    assert client.post(f"{url}/releases", json={"brand": {"colors": {"accent": "red"}}}).status_code == 422


def test_own_texts_are_translated():
    layout = {"footer": "Fuß", "limit": 1, "blocks": [{"id": "a", "kind": "text", "text": "Hallo", "alt": "Bild"}, {"id": "q", "kind": "qr", "text": "https://example.org"}]}
    done = translate.walk({"title": "B", "cover": {}, "chapters": [], "layout": layout}, lambda t, _: t.upper())["layout"]
    assert done["footer"] == "FUSS" and done["blocks"][0]["text"] == "HALLO" and done["blocks"][0]["alt"] == "BILD" and done["blocks"][1]["text"] == "https://example.org"


def test_prompt_for_flyers_advertises_without_inventing():
    from llm import prompts
    topic = {"id": "x-belege", "type": "reference", "title": "Belege"}
    make = lambda form: prompts.fill_messages({"title": "B", "audience": {"name": "I", "description": "d", **form}, "chapters": [{**topic, "text": ""}]}, topic, "h", "m", 20, [])[0]["content"]   # noqa: E731
    assert "Der Text wirbt" in make({"form": "onepager"}) and "Floskeln und Werbung weg" not in make({"form": "onepager"})
    assert "Der Text wirbt" not in make({}) and "Floskeln und Werbung weg" in make({})
