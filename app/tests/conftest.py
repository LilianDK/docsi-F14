"""Gemeinsame Hilfen für die Tests. Start: im Ordner app/ "python -m pytest"."""
import io
import json
import sys
import zipfile
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

WORKSPACE = {"X-Workspace": "a" * 32}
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
    import storage
    monkeypatch.setattr(storage, "WORKSPACES_DIR", tmp_path / "workspaces")
    return tmp_path


class FakeLLM:
    """Ersetzt den KI-Server: jede ausgehende HTTP-Anfrage der App landet hier."""

    def __init__(self):
        self.answer = "## Überblick\n\nText"
        self.status = 200
        self.finish_reason = "stop"
        self.requests: list[dict] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "gemma4:latest"}]})
        self.requests.append(json.loads(request.content))
        if self.status != 200:
            return httpx.Response(self.status, json={"error": {"message": "kaputt"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": self.answer}, "finish_reason": self.finish_reason}]})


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


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    import main
    return TestClient(main.app, headers=WORKSPACE)


@pytest.fixture
def project(client):
    data = make_zip({"shop-main/README.md": "# Shop", "shop-main/shop/__init__.py": "", "shop-main/shop/cart.py": SOURCE})
    response = client.post("/api/projects", files={"files": ("shop.zip", data)})
    assert response.status_code == 200, response.text
    return response.json()
