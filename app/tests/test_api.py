import io
import zipfile

import config


def test_static_page_and_health(client, fake_llm):
    assert "docsi-F14" in client.get("/").text
    health = client.get("/api/health").json()
    assert health["llm"] == "ok" and health["version"]
    assert "0.1.0" in client.get("/api/release-notes").json()["markdown"]


def test_create_list_delete(client, project):
    assert project["name"] == "shop" and project["readme"] == "# Shop"
    assert [p["id"] for p in client.get("/api/projects").json()] == [project["id"]]
    assert client.delete(f"/api/projects/{project['id']}").status_code == 200
    assert client.get(f"/api/projects/{project['id']}").status_code == 404


def test_other_browser_does_not_see_project(client, project):
    other = {"X-Workspace": "b" * 32}
    assert client.get("/api/projects", headers=other).json() == []
    assert client.get(f"/api/projects/{project['id']}", headers=other).status_code == 404


def test_bad_ids_are_rejected(client):
    assert client.get("/api/projects", headers={"X-Workspace": "../../x"}).status_code == 422
    assert client.get("/api/projects/..%5Cx").status_code in (404, 422)


def test_upload_without_python(client):
    response = client.post("/api/projects", files={"files": ("a.txt", b"x")})
    assert response.status_code == 400 and "Keine" in response.json()["detail"]


def test_llm_writes_page_for_audience(client, project, fake_llm):
    fake_llm.answer = "<think>hm</think>\n```markdown\n## Start\n```"
    page = client.post(f"/api/projects/{project['id']}/pages/admin").json()
    assert page["text"] == "## Start" and page["model"] == config.LLM_MODEL and not page["truncated"]
    system, user = (m["content"] for m in fake_llm.requests[0]["messages"])
    assert "Admin" in system and "shop.cart" in user and "_secret" not in user
    assert client.get(f"/api/projects/{project['id']}").json()["pages"]["admin"]["text"] == "## Start"


def test_truncation_and_length_limit_are_reported(client, project, fake_llm, monkeypatch):
    monkeypatch.setattr(config, "LLM_MAX_CHARS", 20)
    fake_llm.finish_reason = "length"
    page = client.post(f"/api/projects/{project['id']}/pages/admin").json()
    assert page["truncated"] and page["cut_off"]


def test_llm_error_keeps_old_text(client, project, fake_llm):
    url = f"/api/projects/{project['id']}/pages/anwender"
    client.put(url, json={"text": "von Hand"})
    fake_llm.status = 500
    response = client.post(url)
    assert response.status_code == 502 and "kaputt" in response.json()["detail"]
    fake_llm.status, fake_llm.answer = 200, "  "
    assert client.post(url).status_code == 502
    assert client.get(f"/api/projects/{project['id']}").json()["pages"]["anwender"]["text"] == "von Hand"


def test_unknown_audience(client, project, fake_llm):
    assert client.post(f"/api/projects/{project['id']}/pages/chef").status_code == 404


def test_export_contains_only_chosen_parts(client, project):
    url = f"/api/projects/{project['id']}"
    client.put(f"{url}/pages/anwender", json={"text": "öffentlich"})
    client.put(f"{url}/pages/admin", json={"text": "GEHEIM"})
    archive = zipfile.ZipFile(io.BytesIO(client.get(f"{url}/export?audience=anwender").content))
    assert "anwender.md" in archive.namelist() and "admin.md" not in archive.namelist()
    everything = "".join(archive.read(n).decode() for n in archive.namelist())
    assert "GEHEIM" not in everything and "referenz" not in everything
    assert client.get(f"{url}/export").status_code == 400
