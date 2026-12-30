"""Anmeldung, Konten und wer was sehen darf."""
import auth
import pytest
from conftest import HEADERS, PASSWORD, browser, release, write

PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 20


def test_setup_needs_the_code_and_works_once():
    anyone = browser()
    assert anyone.get("/api/session").json()["setup"]
    body = {"code": "falsch", "name": "Fremd", "password": PASSWORD}
    auth.time.sleep, sleep = lambda _: None, auth.time.sleep
    try:
        assert anyone.post("/api/setup", json=body).status_code == 401
    finally:
        auth.time.sleep = sleep
    assert anyone.post("/api/setup", json={**body, "code": auth.setup_code}).status_code == 200
    assert browser().post("/api/setup", json={**body, "code": auth.setup_code, "name": "Zweite"}).status_code == 409


def test_login_pauses_after_five_wrong_passwords(client):
    other = browser()
    codes = [other.post("/api/login", json={"name": "Chefin", "password": "falsch"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_cookie_is_hidden_from_scripts_and_other_sites(client):
    cookie = browser().post("/api/login", json={"name": "chefin", "password": PASSWORD}).headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie


def test_nothing_without_login(client, project):
    import main
    from fastapi.routing import iter_route_contexts   # auch die Endpunkte aus app/api, die in main.app.routes nur verschachtelt stehen
    stranger = browser()
    open_paths = {"/api/session", "/api/setup", "/api/login", "/api/logout"}
    checked = 0
    for route in iter_route_contexts(main.app.routes):
        if route.path.startswith("/api/") and route.path not in open_paths:
            path = route.path.replace("{project_id}", project.split("/")[-1])
            for name in ("account_id", "release", "comment_id", "image", "key_id", "entry_id", "spot_id"):
                path = path.replace(f"{{{name}}}", "a" * 32)
            path = path.replace("{book}", "kern").replace("{topic}", "kern-installation").replace("{audience_id}", "auditor").replace("{lang}", "en").replace("{piece}", "a" * 32)
            for method in route.methods - {"HEAD"}:
                assert stranger.request(method, path).status_code == 401, (method, path)
                checked += 1
    assert checked > 25


def test_writing_needs_the_header_of_the_own_page(client, project):
    assert client.post("/api/projects", data={"name": "x"}, headers={"X-Docsi": ""}).status_code == 403


@pytest.mark.parametrize("method, path", [
    ("GET", "/api/accounts"), ("POST", "/api/accounts"), ("GET", "/api/audiences"), ("PUT", "/api/audiences/auditor"),
    ("DELETE", "/api/audiences/auditor"), ("POST", "/api/projects"), ("POST", "{p}/remove"), ("GET", "/api/trash"), ("POST", "/api/trash/" + "a" * 32 + "/restore"), ("POST", "/api/trash/" + "a" * 32 + "/erase"), ("PUT", "{p}/source"), ("GET", "{p}/access"), ("PUT", "{p}/access")])
def test_administration_is_for_administrators(project, member, method, path):
    body = {"name": "Neue Person", "password": PASSWORD, "description": "", "account": "a" * 32, "book": "kern", "level": 3}
    assert member("Ben", kern=3, auditor=3).request(method, path.format(p=project), json=body).status_code == 403


def test_account_sees_only_its_book(client, project, member, fake_llm):
    write(client, project, "kern-installation", "KERN-GEHEIM")
    write(client, project, "auditor-einleitung", "Für die Prüfung")
    core = release(client, project)
    comment = "c" * 32
    client.post(f"{project}/comments", json={"id": comment, "topic": "kern-installation", "text": "KERN-GEHEIM"})
    picture = client.post(f"{project}/books/kern/images", files={"file": ("a.png", PNG)}).json()["id"]
    auditor = member("Ida", auditor=3)

    state = auditor.get(project)
    assert "GEHEIM" not in state.text and [b["id"] for b in state.json()["books"]] == ["auditor"]
    assert state.json()["source"] is None and state.json()["releases"] == []
    for response in (
        auditor.get(f"{project}/releases/{core}"), auditor.get(f"{project}/books/kern/export"),
        auditor.get(f"{project}/books/kern/export?release={core}"), auditor.get(f"{project}/books/auditor/export?release={core}"),
        auditor.get(f"{project}/books/kern/images/{picture}"), auditor.get(f"{project}/books/auditor/images/{picture}"),
        auditor.get(f"{project}/books/auditor/export?reference=true"),
        auditor.post(f"{project}/books/kern/chat", json={"question": "Was?"}),
        auditor.post(f"{project}/books/auditor/chat", json={"question": "Was?", "release": core}),
        write(auditor, project, "kern-installation", "x", rev=1),
        auditor.post(f"{project}/comments", json={"id": "d" * 32, "topic": "kern-installation", "text": "x"}),
        auditor.patch(f"{project}/comments/{comment}", json={"done": True}),
        auditor.put(f"{project}/books/kern/cover", json={"settings": {}, "rev": 0}),
        auditor.put(f"{project}/books/auditor/cover", json={"settings": {"image": picture}, "rev": 0}),
        auditor.post(f"{project}/books/kern/images", files={"file": ("a.png", PNG)}),
        auditor.post(f"{project}/books/kern/releases", json={}),
    ):
        assert response.status_code == 404 and "GEHEIM" not in response.text, response.request.url
    # Die KI liest für einen Entwurf die vollständige Dokumentation. Ohne Leserecht dort gibt es keinen Umweg
    assert auditor.post(f"{project}/topics/auditor-einleitung/draft").status_code == 403
    assert fake_llm.requests == []


def test_level_one_reads_releases_only(client, project, member):
    write(client, project, "kern-installation", "alt")
    first = release(client, project)
    write(client, project, "kern-installation", "IN-ARBEIT", rev=1)
    picture = client.post(f"{project}/books/kern/images", files={"file": ("a.png", PNG)}).json()["id"]
    reader = member("Lea", kern=1)
    state = reader.get(project)
    assert "IN-ARBEIT" not in state.text and state.json()["books"] == [] and len(state.json()["releases"]) == 1
    assert "alt" in reader.get(f"{project}/releases/{first}").text
    assert reader.get(f"{project}/books/kern/export").status_code == 404
    assert reader.get(f"{project}/books/kern/images/{picture}").status_code == 404
    client.put(f"{project}/books/kern/cover", json={"settings": {"image": picture}, "rev": 0})
    release(client, project)
    assert reader.get(f"{project}/books/kern/images/{picture}").content == PNG


def test_level_two_comments_but_does_not_write(client, project, member):
    reader = member("Kim", kern=2)
    assert reader.post(f"{project}/comments", json={"id": "c" * 32, "topic": "kern-installation", "text": "Frage"}).status_code == 200
    assert write(reader, project, "kern-installation", "x").status_code == 404
    assert reader.post(f"{project}/books/kern/releases", json={}).status_code == 404
    assert client.delete(f"{project}/comments/{'c' * 32}").status_code == 403     # nur wer ihn geschrieben hat
    assert reader.delete(f"{project}/comments/{'c' * 32}").status_code == 200


def test_locked_account_is_out_at_once(client, project, member):
    ben = member("Ben", kern=3)
    account = next(a["id"] for a in client.get("/api/accounts").json() if a["name"] == "Ben")
    client.patch(f"/api/accounts/{account}", json={"active": False})
    assert ben.get(project).status_code == 401
    assert browser().post("/api/login", json={"name": "Ben", "password": PASSWORD}).status_code == 401


def test_last_administrator_stays(client):
    me = client.get("/api/session").json()["account"]["id"]
    assert client.patch(f"/api/accounts/{me}", json={"admin": False}).status_code == 409
    assert client.get("/api/accounts").status_code == 200


def test_new_password_signs_out_other_devices(client):
    other = browser("Chefin")
    assert client.patch("/api/me", json={"old_password": "falsch", "password": "ein-neues-wort"}).status_code == 400
    assert client.patch("/api/me", json={"old_password": PASSWORD, "password": "ein-neues-wort"}).status_code == 200
    assert client.get("/api/projects").status_code == 200 and other.get("/api/projects").status_code == 401


def test_headers():
    response = browser().get("/", headers=HEADERS)
    assert "script-src" not in response.headers["content-security-policy"]   # es gilt default-src 'self'
    assert "default-src 'self'" in response.headers["content-security-policy"]
