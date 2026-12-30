"""Gemeinsame Hilfen für die Tests. Start: im Ordner app/ "python -m pytest"."""
import io
import json
import sys
import zipfile
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HEADERS = {"X-Docsi": "1"}   # schickt die Oberfläche bei jedem schreibenden Aufruf mit
PASSWORD = "nur-fuer-tests"
SOURCE = '''"""Rechnet Preise aus."""


class Cart:
    """Warenkorb."""

    def add(self, price: float, *, count: int = 1) -> None:
        """Artikel hinzufügen."""

    def _secret(self):
        pass


async def total(cart: "Cart") -> float:
    return 0.0
'''


def make_zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    """Jeder Test bekommt einen eigenen, leeren Datenordner."""
    import auth
    import config
    import packages
    from llm import limit
    monkeypatch.setattr(packages, "FOLDER", tmp_path / "ohne-projekte")   # mitgelieferte Projekte prüft test_supplied.py
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(auth, "_scrypt", lambda password, salt: password.encode() + salt)   # Rechenzeit sparen
    auth._fails.clear()
    limit._ollama.clear()
    monkeypatch.setattr(config, "LLM_EMBED_MODEL", "")   # Schreibhilfe ohne Modell, test_similar.py stellt eins ein
    return tmp_path


class FakeLLM:
    """Ersetzt den KI-Server: jede ausgehende HTTP-Anfrage der App landet hier."""

    def __init__(self):
        self.answer = "## Überblick\n\nText"   # oder eine Funktion der Anfrage
        self.status = 200
        self.finish_reason = "stop"
        self.requests: list[dict] = []
        self.ollama: dict | None = None   # {num_ctx: Grenze des geladenen Modells, most: höchste}

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "gemma4:latest"}]})
        if "/api/" in request.url.path:   # die eigene Schnittstelle von Ollama, nur wenn ein Test sie einschaltet
            return self.handle_ollama(request)
        self.requests.append(json.loads(request.content))
        if self.status != 200:
            return httpx.Response(self.status, json={"error": {"message": "kaputt"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": self.answer(self.requests[-1]) if callable(self.answer) else self.answer}, "finish_reason": self.finish_reason}]})


    def handle_ollama(self, request: httpx.Request) -> httpx.Response:
        if self.ollama is None:
            return httpx.Response(404)
        path = request.url.path
        if path == "/api/version":
            return httpx.Response(200, json={"version": "0.13.0"})
        if path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": "gemma4:latest", "size": 200, "size_vram": 150, "context_length": self.ollama["num_ctx"]}]})
        if path == "/api/show":
            return httpx.Response(200, json={"model_info": {"gemma4.context_length": self.ollama["most"]}})
        body = json.loads(request.content)
        self.requests.append(body)
        self.ollama["num_ctx"] = body["options"]["num_ctx"]
        if self.status != 200:
            return httpx.Response(self.status, json={"error": "kaputt"})
        if sum(len(m["content"]) for m in body["messages"]) / 3.5 > body["options"]["num_ctx"]:
            return httpx.Response(400, json={"error": "the input length exceeds the context length"})
        return httpx.Response(200, json={"message": {"role": "assistant", "content": self.answer}, "done_reason": self.finish_reason, "prompt_eval_count": 9, "eval_count": 2})


@pytest.fixture
def fake_llm(monkeypatch):
    fake = FakeLLM()
    original = httpx.AsyncClient

    class Client(original):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(fake.handle)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    return fake


def browser(name: str = "", password: str = PASSWORD):
    """Ein eigener Browser, mit name gleich angemeldet."""
    from fastapi.testclient import TestClient
    import main
    client = TestClient(main.app, headers=HEADERS)
    if name:
        assert client.post("/api/login", json={"name": name, "password": password}).status_code == 200
    return client


@pytest.fixture
def client():
    """Angemeldet als Administrator. Die Zielgruppen Auditor und Endnutzer sind schon angelegt."""
    import auth
    client = browser()
    response = client.post("/api/setup", json={"code": auth.setup_code, "name": "Chefin", "password": PASSWORD})
    assert response.status_code == 200, response.text
    return client


@pytest.fixture
def project(client):
    """Adresse eines Projekts mit Code."""
    data = make_zip({"shop-main/README.md": "# Shop", "shop-main/shop/__init__.py": "", "shop-main/shop/cart.py": SOURCE})
    response = client.post("/api/projects", data={"name": "Shop"}, files={"files": ("shop.zip", data)})
    assert response.status_code == 200, response.text
    return f"/api/projects/{response.json()['id']}"


@pytest.fixture
def member(client, project):
    """member("Name", kern=2, auditor=1) legt ein Konto mit diesen Rechten an und meldet es an."""
    def make(name: str, **rights: int):
        account = client.post("/api/accounts", json={"name": name, "password": PASSWORD}).json()["id"]
        for book, level in rights.items():
            assert client.put(f"{project}/access", json={"account": account, "book": book, "level": level}).status_code == 200
        return browser(name)
    return make


def write(client, project: str, topic: str, text: str, rev: int = 0, title: str = "", tables: list | None = None):
    return client.put(f"{project}/topics/{topic}", json={"title": title, "text": text, "tables": tables or [], "rev": rev})


def release(client, project: str, book: str = "kern", **body) -> str:
    response = client.post(f"{project}/books/{book}/releases", json={"why": "Für den Test", **body})
    assert response.status_code == 200, response.text
    return response.json()["id"]
