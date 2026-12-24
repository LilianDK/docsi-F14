"""Projekte im Datenordner: workspaces/<Kennung>/<Projekt>.json.

Die Kennung erzeugt der Browser. Sie trennt nur die Projekte und ist kein Zugriffsschutz.
Gespeichert wird die Bestandsaufnahme (Signaturen, Docstrings, README), nicht der Quellcode.
"""
import json
import os
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import config

WORKSPACES_DIR = Path(config.DATA_DIR) / "workspaces"
_lock = threading.Lock()


class ProjectNotFound(Exception):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _path(workspace: str, project_id: str) -> Path:
    return WORKSPACES_DIR / workspace / f"{project_id}.json"


def _write(path: Path, project: dict) -> None:
    """Erst daneben schreiben, dann austauschen: Bei einem Abbruch bleibt die alte Datei ganz."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    temp.write_text(json.dumps(project, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)


def create(workspace: str, name: str, inventory: dict) -> dict:
    project = {"id": uuid.uuid4().hex, "name": name, "created": now(), **inventory, "pages": {}}
    _write(_path(workspace, project["id"]), project)
    return project


def load(workspace: str, project_id: str) -> dict:
    try:
        return json.loads(_path(workspace, project_id).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ProjectNotFound("Projekt nicht gefunden.") from None


def list_projects(workspace: str) -> list[dict]:
    projects = [json.loads(p.read_text(encoding="utf-8")) for p in (WORKSPACES_DIR / workspace).glob("*.json")]
    projects.sort(key=lambda p: p["created"], reverse=True)
    return [{"id": p["id"], "name": p["name"], "created": p["created"]} for p in projects]


def save_page(workspace: str, project_id: str, audience: str, page: dict) -> dict:
    """Projekt frisch lesen: Während die KI schreibt, kann eine andere Seite gespeichert worden sein."""
    with _lock:
        project = load(workspace, project_id)
        project["pages"][audience] = {**page, "updated": now()}
        _write(_path(workspace, project_id), project)
    return project["pages"][audience]


def delete(workspace: str, project_id: str) -> None:
    with _lock:
        try:
            _path(workspace, project_id).unlink()
        except FileNotFoundError:
            raise ProjectNotFound("Projekt nicht gefunden.") from None


# ---------- KI-Verbindung ----------
@dataclass
class LLMSettings:
    """Verbindung zur KI, ausschließlich aus der .env bzw. den Umgebungsvariablen (im Cluster: ConfigMap/Secret)."""
    base_url: str
    model: str
    api_key: str = ""
    verify_tls: bool = True


def load_llm_settings() -> LLMSettings:
    return LLMSettings(config.LLM_BASE_URL, config.LLM_MODEL, config.LLM_API_KEY, config.LLM_VERIFY_TLS)
