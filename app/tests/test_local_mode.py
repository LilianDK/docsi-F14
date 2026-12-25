"""Ohne Anmeldung auf dem eigenen Rechner. Im Netz darf das nie gelten."""
import pytest
from conftest import HEADERS, PASSWORD, browser

import config
import local_mode


@pytest.fixture
def local(monkeypatch):
    from fastapi.testclient import TestClient
    import main
    monkeypatch.setattr(config, "LOCAL_ACCOUNT", "Testperson")
    monkeypatch.setattr(main, "LOCAL_ACCOUNT", "Testperson")

    def open_as(host="localhost:8770", ip="127.0.0.1", **more):
        async def app(scope, receive, send):
            await main.app({**scope, "client": (ip, 5000)}, receive, send)
        return TestClient(app, base_url=f"http://{host}", headers={**HEADERS, **more})
    return open_as


def test_opens_without_login_and_keeps_the_account(local):
    me = local().get("/api/session").json()
    assert me["account"]["name"] == "Testperson" and me["account"]["admin"] and not me["setup"]
    again = local().get("/api/session").json()
    assert again["account"]["id"] == me["account"]["id"] and len(again["local"]) == 1


def test_uses_an_existing_administrator(client, local):
    assert local().get("/api/session").json()["account"]["name"] == "Chefin"


def test_switched_account_has_only_its_own_rights(local):
    mine = local()
    mine.get("/api/session")
    other = mine.post("/api/accounts", json={"name": "Gast", "password": PASSWORD}).json()["id"]
    assert mine.post("/api/local/switch", json={"account": other}).status_code == 200
    assert mine.get("/api/session").json()["account"]["name"] == "Gast"
    assert mine.get("/api/accounts").status_code == 403


@pytest.mark.parametrize("where", [{"ip": "192.168.0.7"}, {"host": "192.168.0.7:8770"}, {"host": "boese.example"}, {"x-forwarded-for": "10.0.0.1"}, {"origin": "http://boese.example"}, {"origin": "null"}])
def test_nobody_else_gets_in(local, where):
    guest = local(**where)
    assert guest.get("/api/session").status_code == 403
    assert guest.get("/").status_code == 403


def test_refuses_to_start_on_the_network(monkeypatch):
    local_mode.refuse_network(["uvicorn", "--host", "0.0.0.0"])   # mit Anmeldung ist das in Ordnung
    monkeypatch.setattr(config, "LOCAL_ACCOUNT", "Testperson")
    local_mode.refuse_network(["uvicorn", "main:app"])
    local_mode.refuse_network(["uvicorn", "--host", "127.0.0.1"])
    for args in (["uvicorn", "--host", "0.0.0.0"], ["uvicorn", "--host=192.168.0.7"]):
        with pytest.raises(SystemExit):
            local_mode.refuse_network(args)


def test_normal_mode_still_asks(client):
    assert browser().get("/api/session").json()["account"] is None
    assert client.post("/api/local/switch", json={"account": "0" * 32}).status_code == 404


def test_open_access_lets_everyone_in_only_when_switched_on(local, monkeypatch):
    far = {"host": "docsi.example", "ip": "10.1.2.3", "x-forwarded-for": "10.0.0.1"}
    assert local(**far).get("/api/session").status_code == 403
    monkeypatch.setattr(config, "OPEN_ACCESS", True)
    local_mode.refuse_network(["uvicorn", "--host", "0.0.0.0"])
    guest = local(**far)
    me = guest.get("/api/session").json()
    assert me["account"]["admin"] and not me["setup"]
    # Schreiben geht weiter nur aus der eigenen Oberfläche, nicht von einer fremden Seite
    guest.headers.pop("x-docsi")
    assert guest.post("/api/accounts", json={"name": "Gast", "password": PASSWORD}).status_code == 403
