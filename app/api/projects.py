"""Projekte, Zielgruppen und wer welches Buch lesen oder bearbeiten darf."""
import hashlib
import re
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Header, HTTPException, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

import book_template
import books
import code_facts
import config
import database as db
import inventory
import packages
import sheets
from api.common import Account, Admin, Id, Key, Name

MAX_BYTES = config.MAX_UPLOAD_MB * 1024 * 1024
router = APIRouter()


def _read_upload(files: list[UploadFile]) -> dict:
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
    return found


@router.get("/api/projects")
def list_projects(account: Account):
    with db.read() as c:
        return books.list_projects(c, account)


def _take_in(admin: dict, project_id: str, files: list[UploadFile]) -> dict | None:
    """Code eines Projekts übernehmen, liefert das neue Delta-Sheet. Einzelne Dateien sind kein ganzer Stand und ergeben keins."""
    if len(files) == 1 and (files[0].filename or "").lower().endswith(".zip"):
        data = files[0].file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, f"Upload größer als {config.MAX_UPLOAD_MB} MB.")
        label = {"source": "zip", "name": files[0].filename[:200], "before": "", "after": "hochgeladen", "commits": []}
        return sheets.take_in(admin, project_id, inventory.unpack(data, code_facts.wanted, MAX_BYTES * 4, code_facts.MAX_FILES), label)["sheet"]
    found = _read_upload(files)
    with db.write() as c:
        books.project_row(c, project_id)
        c.execute("UPDATE projects SET inventory = ? WHERE id = ?", (db.dumps(found), project_id))


@router.post("/api/projects")
async def create_project(admin: Admin, name: Annotated[Name, Form()], files: list[UploadFile] = File([])):
    """Projekt anlegen, mit oder ohne Code. Den Code kann man jederzeit nachreichen oder erneuern."""
    project_id = db.new_id()

    def create():
        with db.write() as c:
            c.execute("INSERT INTO projects (id, name, created, inventory) VALUES (?, ?, ?, ?)", (project_id, name, db.now(), db.dumps(inventory.EMPTY)))
        try:
            return files and _take_in(admin, project_id, files)
        except Exception:   # unlesbarer Code: dann auch kein leeres Projekt
            with db.write() as c:
                c.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            raise
    await run_in_threadpool(create)
    return {"id": project_id}


@router.put("/api/projects/{project_id}/source")
async def replace_source(project_id: Id, admin: Admin, files: list[UploadFile] = File(...)):
    """Neuen Stand des Codes einlesen: {sheet}. Texte, Kommentare und Releases bleiben."""
    sheet = await run_in_threadpool(_take_in, admin, project_id, files)
    sheets.explain_later(project_id)
    return {"sheet": sheet}


# ---------- Als Datei sichern und einlesen (nur Administratoren), siehe packages.py ----------
@router.get("/api/projects/{project_id}/package")
def get_package(project_id: Id, _admin: Admin):
    with db.read() as c:
        name = re.sub(r"[^A-Za-z0-9_-]+", "-", books.project_row(c, project_id)["name"]).strip("-") or "projekt"
        files = packages.export(c, project_id)
    return Response(packages.as_zip(files), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}.docsi.zip"'})


@router.post("/api/packages")
def add_package(admin: Admin, file: UploadFile = File(...)):
    """Immer ein neues Projekt, auch wenn es den Namen schon gibt."""
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"Upload größer als {config.MAX_UPLOAD_MB} MB.")
    found = inventory.unpack(data, packages.wanted, packages.MOST, packages.FILES, strip=False)
    with db.write() as c:
        return {"id": packages.take_in(c, found, admin["id"])}


# ---------- Papierkorb (nur Administratoren) ----------
class Confirm(BaseModel):
    name: str = Field(max_length=200)   # der eingetippte Projektname


@router.get("/api/trash")
def get_trash(_admin: Admin):
    with db.read() as c:
        return books.trash(c)


@router.post("/api/projects/{project_id}/remove")
def remove_project(project_id: Id, body: Confirm, admin: Admin):
    with db.write() as c:
        books.remove(c, admin, project_id, body.name)
    return {}


@router.post("/api/trash/{project_id}/restore")
def restore_project(project_id: Id, _admin: Admin):
    with db.write() as c:
        books.restore(c, project_id)
    return {}


@router.post("/api/trash/{project_id}/erase")
def erase_project(project_id: Id, body: Confirm, _admin: Admin):
    with db.write() as c:
        books.erase(c, project_id, body.name)
    return {}


@router.get("/api/projects/{project_id}")
def get_project(project_id: Id, account: Account, if_none_match: Annotated[str | None, Header()] = None):
    """Ganzer Stand eines Projekts für dieses Konto. Die Oberfläche fragt regelmäßig nach, unverändert kommt nur 304."""
    with db.read() as c:
        body = db.dumps(books.state(c, account, project_id)).encode()
    etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
    headers = {"ETag": etag, "Cache-Control": "private, no-cache"}
    if if_none_match == etag:
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="application/json", headers=headers)


# ---------- Zugriff (nur Administratoren) ----------
class Access(BaseModel):
    account: str = Field(pattern=r"^[0-9a-f]{32}$")  # Konto, das den Zugriff bekommt
    book: str = Field(pattern=r"^[a-z0-9-]{1,80}$")  # Buch, für das er gilt
    level: int = Field(ge=0, le=books.EDIT)  # Recht: 0 = keins, 1 = Releases lesen, 2 = kommentieren, 3 = bearbeiten


@router.get("/api/projects/{project_id}/access")
def get_access(project_id: Id, _admin: Admin):
    with db.read() as c:
        books.project_row(c, project_id)
        return [dict(r) for r in c.execute("SELECT account, book, level FROM access WHERE project = ? AND level > 0", (project_id,))]


@router.put("/api/projects/{project_id}/access")
def set_access(project_id: Id, body: Access, _admin: Admin):
    with db.write() as c:
        books.project_row(c, project_id)
        if not c.execute("SELECT 1 FROM accounts WHERE id = ?", (body.account,)).fetchone() or body.book not in {
                book_template.CORE_ID, *(r["id"] for r in c.execute("SELECT id FROM audiences"))}:
            raise books.NotFound("Konto oder Buch nicht gefunden.")
        c.execute("INSERT OR REPLACE INTO access (project, account, book, level) VALUES (?, ?, ?, ?)", (project_id, body.account, body.book, body.level))
    return {}


# ---------- Zielgruppen (nur Administratoren) ----------
class Audience(BaseModel):
    name: str = Field(max_length=60)  # Name der Zielgruppe
    description: str = Field(max_length=2000)  # wer die Zielgruppe ist und was sie braucht
    form: Literal["", "onepager", "sheet"] = ""   # Gliederung: nach der Norm, One-Pager oder Produktblatt


@router.get("/api/audiences")
def list_audiences(_admin: Admin):
    with db.read() as c:
        return books.audiences(c)


@router.put("/api/audiences/{audience_id}")
def change_audience(audience_id: Key, body: Audience, _admin: Admin):
    """Anlegen, ändern, oder eine entfernte Zielgruppe samt ihrem Buch zurückholen. Die Kennung wählt die Oberfläche."""
    with db.write() as c:
        if c.execute("UPDATE audiences SET name = ?, description = ?, form = ?, removed = 0 WHERE id = ?", (body.name, body.description, body.form, audience_id)).rowcount:
            return {}
        if not re.fullmatch(r"u[0-9a-f]{16}", audience_id):
            raise books.NotFound("Diese Zielgruppe gibt es nicht.")
        position = c.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM audiences").fetchone()[0]
        c.execute("INSERT INTO audiences (id, name, description, position, form) VALUES (?, ?, ?, ?, ?)", (audience_id, body.name, body.description, position, body.form))
    return {}


@router.delete("/api/audiences/{audience_id}")
def remove_audience(audience_id: Key, _admin: Admin):
    """Blendet das Buch aus. Texte und Releases bleiben gespeichert."""
    with db.write() as c:
        c.execute("UPDATE audiences SET removed = 1 WHERE id = ?", (audience_id,))
    return {}
