"""Abgleich mit Code und bestehender Dokumentation: Verbindung zum Repository, Abruf, Hochladen und Delta-Sheets."""
import re
from typing import Annotated, Literal

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, StringConstraints

import books
import code_facts
import config
import database as db
import documents
import inventory
import llm
import repos
import sheets
import vectors
from api.common import LLM_ERRORS, Account, Admin, Id, llm_failed

router = APIRouter()
Topic = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,80}$")]


# ---------- Verbindung (nur Administratoren) ----------
class Repo(BaseModel):
    kind: Literal["", "gitlab", "github"] = ""   # leer: aus der Adresse
    url: str = Field(max_length=500)  # Adresse des Repositorys
    branch: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\s~^:?*\[\\]+$")] = "main"  # Branch, der gelesen wird
    token: str | None = Field(None, max_length=500)   # None: den gespeicherten behalten


@router.put("/api/projects/{project_id}/repo")
def connect(project_id: Id, body: Repo, _admin: Admin):
    try:
        url = repos.check(body.url)
    except repos.RepoError as exc:
        raise HTTPException(400, str(exc)) from None
    with db.write() as c:
        books.project_row(c, project_id)
        old = c.execute("SELECT * FROM repos WHERE project = ?", (project_id,)).fetchone()
        if body.token is None and old and old["token"] and old["url"].split("/")[:3] != url.split("/")[:3]:
            raise HTTPException(400, "Die Adresse zeigt auf einen anderen Server. Bitte den Zugriffsschlüssel dafür neu eingeben.")
        token = old["token"] if body.token is None and old else (body.token or "").strip()
        sha = old["sha"] if old and (old["url"], old["branch"]) == (url, body.branch) else ""
        c.execute("INSERT OR REPLACE INTO repos (project, kind, url, branch, token, sha, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                  (project_id, body.kind or repos.guess(url), url, body.branch, token, sha, old["at"] if sha else None))
    return {}


@router.delete("/api/projects/{project_id}/repo")
def disconnect(project_id: Id, _admin: Admin):
    """Verbindung und Schlüssel entfernen. Blätter und Texte bleiben."""
    with db.write() as c:
        books.project_row(c, project_id)
        c.execute("DELETE FROM repos WHERE project = ?", (project_id,))
    return {}


@router.post("/api/projects/{project_id}/repo/fetch")
async def fetch(project_id: Id, account: Account):
    """Neuen Stand holen: {sheet, same}. sheet ist None, wenn es nichts zu dokumentieren gibt."""
    def look():
        with db.read() as c:
            sheets.require(c, account, project_id)
            row = c.execute("SELECT * FROM repos WHERE project = ?", (project_id,)).fetchone()
            if not row:
                raise books.NotFound("Das Projekt ist noch mit keinem Repository verbunden.")
            return dict(row), sheets.snapshot(c, project_id) is None
    repo, empty = await run_in_threadpool(look)
    if empty:
        repo["sha"] = ""
    try:
        found = await repos.fetch(repo)
    except repos.RepoError as exc:
        raise HTTPException(502, str(exc)) from None
    if not found:
        return {"sheet": None, "same": True}

    def store():
        files = inventory.unpack(found["archive"], code_facts.wanted, config.MAX_UPLOAD_MB * 4 * 1024 * 1024, code_facts.MAX_FILES)
        label = {"source": repo["kind"], "name": f"{repo['url'].split('/', 3)[3]}, {repo['branch']}", "before": repo["sha"][:10], "after": found["sha"][:10], "commits": found["commits"]}
        return sheets.take_in(account, project_id, files, label, {"sha": found["sha"], "url": repo["url"]})
    done = await run_in_threadpool(store)
    sheets.explain_later(project_id)
    return {"sheet": done["sheet"], "same": False}


# ---------- Bestehende Dokumentation ----------
@router.post("/api/projects/{project_id}/document")
async def add_document(project_id: Id, account: Account, file: UploadFile = File(...)):
    """Word- oder HTML-Datei einlesen: {sheet}. In die Dokumentation kommt noch nichts."""
    def store():
        with db.read() as c:
            sheets.require(c, account, project_id)
        most = config.MAX_UPLOAD_MB * 1024 * 1024
        data = file.file.read(most + 1)
        if len(data) > most:
            raise HTTPException(413, f"Upload größer als {config.MAX_UPLOAD_MB} MB.")
        try:
            found, notes = documents.read(file.filename or "", data, most * 4)
        except documents.DocumentError as exc:
            raise HTTPException(400, str(exc)) from None
        return sheets.take_document(account, project_id, file.filename or "Dokument", found, notes)
    sheet = await run_in_threadpool(store)
    sheets.explain_later(project_id)
    return {"sheet": sheet}


class Taken(BaseModel):
    rows: list[Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]] = Field(max_length=sheets.MAX_ROWS)  # Zeilen des Blatts, die übernommen werden
    topic: Topic | None = None                       # leer: der vorgeschlagene Abschnitt
    text: str | None = Field(None, max_length=200_000)   # nur für eine Zeile: der geänderte Text


@router.post("/api/projects/{project_id}/sheets/{sheet}/take")
async def take(project_id: Id, sheet: Id, body: Taken, account: Account):
    if body.text is not None and len(body.rows) != 1:
        raise HTTPException(400, "Geänderter Text gilt nur für eine Zeile.")

    def save():
        with db.write() as c:
            return sheets.take(c, account, project_id, sheet, body.rows, body.topic or "", body.text)
    count = await run_in_threadpool(save)
    vectors.index_later(project_id)
    return {"count": count}


# ---------- Blätter ----------
@router.get("/api/projects/{project_id}/sheets")
def list_sheets(project_id: Id, account: Account):
    with db.read() as c:
        return sheets.overview(c, account, project_id)


@router.get("/api/projects/{project_id}/sheets/{sheet}")
async def get_sheet(project_id: Id, sheet: Id, account: Account):
    def look():
        with db.read() as c:
            return sheets.read(c, account, project_id, sheet)
    found = await run_in_threadpool(look)
    if found["waiting"] and not found["closed"]:
        sheets.explain_later(project_id)   # nach einem Neustart geht die Prüfung hier weiter
    return found


@router.post("/api/projects/{project_id}/sheets/{sheet}/again")
async def again(project_id: Id, sheet: Id, account: Account):
    def reset():
        with db.write() as c:
            sheets.again(c, account, project_id, sheet)
    await run_in_threadpool(reset)
    sheets.explain_later(project_id)
    return {}


class Written(BaseModel):
    topic: Topic  # Abschnitt, in den geschrieben wird
    text: str = Field("", max_length=5000)  # Absatz, der ans Ende kommt
    cells: list[Annotated[str, Field(max_length=2000)]] = Field([], max_length=30)  # Zellen einer neuen Tabellenzeile, leer = Absatz


@router.post("/api/projects/{project_id}/sheets/{sheet}/rows/{row}/write")
async def write(project_id: Id, sheet: Id, row: Id, body: Written, account: Account):
    def save():
        with db.write() as c:
            sheets.write(c, account, project_id, sheet, row, body.topic, body.text, body.cells)
    await run_in_threadpool(save)
    vectors.index_later(project_id)
    return {}


class Replaced(BaseModel):
    index: int = Field(ge=0, le=100)  # Nummer der betroffenen Stelle in der Zeile, ab 0
    text: str = Field(max_length=5000)  # neuer Text der Stelle


@router.post("/api/projects/{project_id}/sheets/{sheet}/rows/{row}/replace")
async def replace(project_id: Id, sheet: Id, row: Id, body: Replaced, account: Account):
    def save():
        with db.write() as c:
            sheets.replace(c, account, project_id, sheet, row, body.index, body.text)
    await run_in_threadpool(save)
    vectors.index_later(project_id)
    return {}


class Where(BaseModel):
    topic: Topic  # Abschnitt, um den es geht


@router.post("/api/projects/{project_id}/sheets/{sheet}/rows/{row}/wording")
async def wording(project_id: Id, sheet: Id, row: Id, body: Where, account: Account):
    try:
        return await sheets.wording(account, project_id, sheet, row, body.topic)
    except LLM_ERRORS as exc:
        raise llm_failed(exc, llm.settings()) from None


class Decided(BaseModel):
    rows: list[Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]] = Field(max_length=sheets.MAX_ROWS)  # Zeilen des Blatts, für die die Entscheidung gilt
    status: Literal["open", "ignored", "taken"]  # wieder offen, nicht relevant oder schon dokumentiert
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""  # Begründung, bei „nicht relevant“ Pflicht
    topic: Topic | None = None  # Abschnitt, in dem es schon steht


@router.post("/api/projects/{project_id}/sheets/{sheet}/decide")
def decide(project_id: Id, sheet: Id, body: Decided, account: Account):
    if body.status == "taken" and not body.topic:
        raise HTTPException(400, "Bitte den Abschnitt wählen, in dem es steht.")
    with db.write() as c:
        sheets.decide(c, account, project_id, sheet, body.rows, body.status, body.reason, body.topic or "")
    return {}


@router.post("/api/projects/{project_id}/sheets/{sheet}/close")
def close(project_id: Id, sheet: Id, account: Account):
    with db.write() as c:
        sheets.close(c, account, project_id, sheet)
    return {}


@router.get("/api/projects/{project_id}/sheets/{sheet}/excel")
def excel(project_id: Id, sheet: Id, account: Account):
    with db.read() as c:
        found, name = sheets.read(c, account, project_id, sheet), books.project_row(c, project_id)["name"]
    plain = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.") or "Projekt"
    return Response(sheets.excel(found, name), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="Delta-Sheet-{found["n"]}-{plain}.xlsx"'})
