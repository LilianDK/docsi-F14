"""docsi-F14 · Software-Dokumentation nach Zielgruppen: Web-Oberfläche und API.

Aufbau:
  inventory.py      Python-Projekt vollständig erfassen (nur lesen, nie ausführen)
  audiences.py      Zielgruppen und worauf es ihnen ankommt
  llm/              Aufrufe an die interne KI (Prompt, HTTP)
  sphinx_export.py  Sphinx-Projekt als ZIP
  storage.py        Projekte je Browser speichern, KI-Verbindung aus der .env
  static/           Oberfläche (Aussehen: static/css/theme.css)
"""
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi import Path as PathParam
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import audiences
import config
import inventory
import llm
import sphinx_export
import storage
import tracing

HERE = Path(__file__).parent
# Versionsnummer steht in app/VERSION (bei jeder Änderung hochzählen), Release Notes in app/RELEASE_NOTES.md
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
BUILD = os.getenv("APP_BUILD", "").strip()  # im Cluster der Image-Tag (sha-…), nur in /api/health
MAX_BYTES = config.MAX_UPLOAD_MB * 1024 * 1024


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    tracing.flush()  # offene Langfuse-Traces beim Beenden senden


app = FastAPI(title="docsi-F14", version=VERSION, lifespan=lifespan)

# Kennung des Browsers (von der Oberfläche erzeugt). Keine Anmeldung: Sie trennt nur die Projekte.
Workspace = Annotated[str, Header(alias="X-Workspace", pattern=r"^[0-9a-f]{32}$")]
ProjectId = Annotated[str, PathParam(pattern=r"^[0-9a-f]{32}$")]


class PageText(BaseModel):
    text: str = Field(max_length=500_000)


@app.exception_handler(storage.ProjectNotFound)
async def project_not_found(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(inventory.InventoryError)
async def inventory_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


def get_audience(audience: str) -> dict:
    if audience not in audiences.AUDIENCES:
        raise HTTPException(404, "Zielgruppe nicht gefunden.")
    return audiences.AUDIENCES[audience]


# ---------- Status ----------
@app.get("/healthz")
def healthz():
    """Leichter Lebenszeichen-Check für Kubernetes (prüft die KI nicht)."""
    return {"status": "ok"}


@app.get("/api/health")
async def health():
    return {"app": "ok", "version": VERSION, "build": BUILD, "tracing": tracing.enabled(),
            **await llm.check(storage.load_llm_settings())}


@app.get("/api/release-notes")
def release_notes():
    return {"version": VERSION, "markdown": (HERE / "RELEASE_NOTES.md").read_text(encoding="utf-8")}


@app.get("/api/audiences")
def list_audiences():
    return audiences.public()


# ---------- Projekte ----------
def _view(project: dict) -> dict:
    return {**project, "coverage": inventory.coverage(project["modules"])}


@app.get("/api/projects")
def list_projects(workspace: Workspace):
    return storage.list_projects(workspace)


@app.post("/api/projects")
def create_project(workspace: Workspace, files: list[UploadFile] = File(...), name: str = Form("", max_length=80)):
    """ZIP-Archiv oder einzelne Python-Dateien erfassen."""
    uploads, total = [], 0
    for file in files:
        data = file.file.read(MAX_BYTES - total + 1)
        total += len(data)
        if total > MAX_BYTES:
            raise HTTPException(413, f"Upload größer als {config.MAX_UPLOAD_MB} MB.")
        uploads.append((file.filename or "datei", data))
    sources, notes = inventory.read_sources(uploads, MAX_BYTES * 4)
    found = inventory.build(sources)
    found["notes"] = notes + found["notes"]
    fallback = re.sub(r"\.(zip|py)$", "", uploads[0][0], flags=re.I)[:80]
    return _view(storage.create(workspace, name.strip() or fallback, found))


@app.get("/api/projects/{project_id}")
def get_project(project_id: ProjectId, workspace: Workspace):
    return _view(storage.load(workspace, project_id))


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: ProjectId, workspace: Workspace):
    storage.delete(workspace, project_id)
    return {"deleted": project_id}


# ---------- Seiten je Zielgruppe ----------
@app.post("/api/projects/{project_id}/pages/{audience}")
async def write_page(project_id: ProjectId, audience: str, workspace: Workspace):
    """Seite von der KI schreiben lassen und speichern. Bei einem Fehler bleibt der alte Text."""
    target = get_audience(audience)
    project = await run_in_threadpool(storage.load, workspace, project_id)
    settings = storage.load_llm_settings()
    try:
        page = await llm.write_page(project, target, settings)
    except (httpx.HTTPError, llm.ApiKeyError, llm.LLMAnswerError) as exc:
        raise HTTPException(502, llm.error_text(exc, settings)) from exc
    return await run_in_threadpool(storage.save_page, workspace, project_id, audience, page)


@app.put("/api/projects/{project_id}/pages/{audience}")
def save_page(project_id: ProjectId, audience: str, body: PageText, workspace: Workspace):
    """Von Hand geänderten Text speichern."""
    get_audience(audience)
    return storage.save_page(workspace, project_id, audience,
                             {"text": body.text, "model": None, "truncated": False, "cut_off": False})


@app.get("/api/projects/{project_id}/export")
def export(project_id: ProjectId, workspace: Workspace, audience: Annotated[list[str], Query()] = [],
           reference: bool = False):
    """Sphinx-Projekt mit genau den gewählten Teilen."""
    project = storage.load(workspace, project_id)
    if not reference and not set(audience) & set(project["pages"]):
        raise HTTPException(400, "Bitte mindestens eine Seite mit Text oder die Referenz auswählen.")
    filename = re.sub(r"[^A-Za-z0-9._-]+", "-", project["name"]).strip("-.") or "projekt"
    return Response(sphinx_export.build_zip(project, audience, reference), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{filename}-docs.zip"'})


# ---------- Oberfläche ----------
@app.middleware("http")
async def no_stale_static(request, call_next):
    """Browser soll Oberflächen-Dateien immer neu prüfen, damit nach einem Update kein alter Stand gemischt wird."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.mount("/", StaticFiles(directory=HERE / "static", html=True), name="static")
