"""docsi-F14 · Software-Dokumentation als Bücher: Web-Oberfläche und API.

Aufbau:
  auth.py           Konten, Passwörter, Sitzungen
  books.py          Bücher zusammensetzen und Rechte prüfen (jeder Zugriff auf Inhalte)
  book_template.py  Kapitel und Abschnitte der Bücher, nach DITA typisiert
  changes.py        Änderungen zwischen zwei Releases
  links.py          Links im Text und Nummerierung
  database.py       SQLite im Datenordner
  inventory.py      Python-Projekt vollständig erfassen (nur lesen, nie ausführen)
  llm/              Aufrufe an die interne KI (Prompts, HTTP)
  similar.py        Schreibhilfe: Doppeltes finden, Links vorschlagen
  sphinx_export.py  Buch als Sphinx-Projekt (ZIP)
  tables.py         Tabellen: Format, Text daraus, Umwandlung für KI und Export
  static/           Oberfläche (Aussehen: static/design)
"""
import hashlib
import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import httpx
from fastapi import Cookie, Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi import Path as PathParam
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

import auth
import book_template
import books
import changes
import config
import database as db
import inventory
import links
import llm
import similar
import sphinx_export
import style
import tables
import tracing

HERE = Path(__file__).parent
# Versionsnummer steht in app/VERSION (bei jeder Änderung hochzählen), Release Notes in app/RELEASE_NOTES.md
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
BUILD = os.getenv("APP_BUILD", "").strip()  # im Cluster der Image-Tag (sha-…), nur in /api/health
MAX_BYTES = config.MAX_UPLOAD_MB * 1024 * 1024


@asynccontextmanager
async def lifespan(_app: FastAPI):
    auth.announce_setup()
    yield
    tracing.flush()  # offene Langfuse-Traces beim Beenden senden


app = FastAPI(title="docsi-F14", version=VERSION, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

Id = Annotated[str, PathParam(pattern=r"^[0-9a-f]{32}$")]
Key = Annotated[str, PathParam(pattern=r"^[a-z0-9-]{1,80}$")]   # Buch, Zielgruppe oder Abschnitt
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=200)]
Animal = Literal[auth.ANIMALS]


@app.exception_handler(auth.AuthError)
async def auth_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.exception_handler(books.NotFound)
async def not_found(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(books.Conflict)
async def conflict(_request, exc):
    return JSONResponse({"detail": str(exc), "current": exc.current}, status_code=409)


@app.exception_handler(inventory.InventoryError)
async def inventory_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(tables.TableError)
async def table_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


# ---------- Anmeldung ----------
def signed_in(session: Annotated[str | None, Cookie(alias=auth.COOKIE)] = None) -> dict:
    account = auth.account_for(session)
    if not account:
        raise auth.AuthError("Bitte anmelden.")
    return account


def administrator(account: Annotated[dict, Depends(signed_in)]) -> dict:
    if not account["admin"]:
        raise HTTPException(403, "Das dürfen nur Administratoren.")
    return account


Account = Annotated[dict, Depends(signed_in)]
Admin = Annotated[dict, Depends(administrator)]


def _set_cookie(request: Request, response: Response, token: str) -> None:
    secure = "https" in (request.url.scheme, request.headers.get("x-forwarded-proto", ""))
    response.set_cookie(auth.COOKIE, token, max_age=auth.SESSION_DAYS * 86400, httponly=True, samesite="strict", secure=secure)


class Login(BaseModel):
    name: str = Field(max_length=60)
    password: str = Field(max_length=200)


class Setup(BaseModel):
    code: str = Field(max_length=40)
    name: Name
    password: Password
    animal: Animal = "eule"


@app.get("/api/session")
def session(token: Annotated[str | None, Cookie(alias=auth.COOKIE)] = None):
    account = auth.account_for(token)
    return {"version": VERSION, "account": account, "setup": not account and auth.needs_setup()}


@app.post("/api/setup")
def setup(body: Setup, request: Request, response: Response):
    token = auth.setup(body.code, body.name, body.password, body.animal)
    audience_id, name, description = book_template.FIRST_AUDIENCE
    with db.write() as c:
        c.execute("INSERT OR IGNORE INTO audiences (id, name, description, position) VALUES (?, ?, ?, 0)", (audience_id, name, description))
    _set_cookie(request, response, token)
    return auth.account_for(token)


@app.post("/api/login")
def login(body: Login, request: Request, response: Response):
    token = auth.login(body.name.strip(), body.password)
    _set_cookie(request, response, token)
    return auth.account_for(token)


@app.post("/api/logout")
def logout(response: Response, token: Annotated[str | None, Cookie(alias=auth.COOKIE)] = None):
    auth.logout(token)
    response.delete_cookie(auth.COOKIE)
    return {}


class Me(BaseModel):
    animal: Animal | None = None
    old_password: str | None = Field(None, max_length=200)
    password: Password | None = None


@app.patch("/api/me")
def change_me(body: Me, account: Account, token: Annotated[str | None, Cookie(alias=auth.COOKIE)] = None):
    """Eigenes Tier oder Passwort ändern. Ein neues Passwort meldet alle anderen Geräte ab."""
    if body.password:
        with db.read() as c:
            stored = c.execute("SELECT password FROM accounts WHERE id = ?", (account["id"],)).fetchone()["password"]
        if not auth.check_password(body.old_password or "", stored):
            raise HTTPException(400, "Das bisherige Passwort stimmt nicht.")
    with db.write() as c:
        if body.animal:
            c.execute("UPDATE accounts SET animal = ? WHERE id = ?", (body.animal, account["id"]))
        if body.password:
            c.execute("UPDATE accounts SET password = ? WHERE id = ?", (auth.hash_password(body.password), account["id"]))
            c.execute("DELETE FROM sessions WHERE account = ? AND token != ?", (account["id"], hashlib.sha256((token or "").encode()).hexdigest()))
    return auth.account_for(token)


# ---------- Konten und Rechte (nur Administratoren) ----------
class NewAccount(BaseModel):
    name: Name
    password: Password
    admin: bool = False


class AccountChange(BaseModel):
    password: Password | None = None
    admin: bool | None = None
    active: bool | None = None


class Access(BaseModel):
    account: str = Field(pattern=r"^[0-9a-f]{32}$")
    book: str = Field(pattern=r"^[a-z0-9-]{1,80}$")
    level: int = Field(ge=0, le=books.EDIT)


@app.get("/api/accounts")
def list_accounts(_admin: Admin):
    with db.read() as c:
        rows = c.execute("SELECT id, name, animal, admin, active FROM accounts ORDER BY active DESC, name")
        return [{**r, "admin": bool(r["admin"]), "active": bool(r["active"])} for r in rows]


@app.post("/api/accounts")
def create_account(body: NewAccount, _admin: Admin):
    hashed = auth.hash_password(body.password)
    with db.write() as c:
        if c.execute("SELECT 1 FROM accounts WHERE name = ?", (body.name,)).fetchone():
            raise HTTPException(409, "Diesen Namen gibt es schon.")
        count = c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
        return {"id": auth.insert_account(c, body.name, hashed, auth.ANIMALS[count % len(auth.ANIMALS)], body.admin)}


@app.patch("/api/accounts/{account_id}")
def change_account(account_id: Id, body: AccountChange, _admin: Admin):
    """Konten werden gesperrt statt gelöscht, damit ihr Name an Texten und Releases stehen bleibt."""
    with db.write() as c:
        if not c.execute("SELECT 1 FROM accounts WHERE id = ?", (account_id,)).fetchone():
            raise books.NotFound("Dieses Konto gibt es nicht.")
        if body.password:
            c.execute("UPDATE accounts SET password = ? WHERE id = ?", (auth.hash_password(body.password), account_id))
        for column, value in (("admin", body.admin), ("active", body.active)):
            if value is not None:
                c.execute(f"UPDATE accounts SET {column} = ? WHERE id = ?", (int(value), account_id))
        if body.password or body.active is False:
            c.execute("DELETE FROM sessions WHERE account = ?", (account_id,))
        if not c.execute("SELECT 1 FROM accounts WHERE admin = 1 AND active = 1").fetchone():
            raise HTTPException(409, "Mindestens ein aktives Administrator-Konto muss bleiben.")
    return {}


@app.get("/api/projects/{project_id}/access")
def get_access(project_id: Id, _admin: Admin):
    with db.read() as c:
        books.project_row(c, project_id)
        return [dict(r) for r in c.execute("SELECT account, book, level FROM access WHERE project = ? AND level > 0", (project_id,))]


@app.put("/api/projects/{project_id}/access")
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
    name: str = Field(max_length=60)
    description: str = Field(max_length=2000)


@app.get("/api/audiences")
def list_audiences(_admin: Admin):
    with db.read() as c:
        return books.audiences(c)


@app.put("/api/audiences/{audience_id}")
def change_audience(audience_id: Key, body: Audience, _admin: Admin):
    """Anlegen, ändern, oder eine entfernte Zielgruppe samt ihrem Buch zurückholen. Die Kennung wählt die Oberfläche."""
    with db.write() as c:
        if c.execute("UPDATE audiences SET name = ?, description = ?, removed = 0 WHERE id = ?", (body.name, body.description, audience_id)).rowcount:
            return {}
        if not re.fullmatch(r"u[0-9a-f]{16}", audience_id):
            raise books.NotFound("Diese Zielgruppe gibt es nicht.")
        position = c.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM audiences").fetchone()[0]
        c.execute("INSERT INTO audiences (id, name, description, position) VALUES (?, ?, ?, ?)", (audience_id, body.name, body.description, position))
    return {}


@app.delete("/api/audiences/{audience_id}")
def remove_audience(audience_id: Key, _admin: Admin):
    """Blendet das Buch aus. Texte und Releases bleiben gespeichert."""
    with db.write() as c:
        c.execute("UPDATE audiences SET removed = 1 WHERE id = ?", (audience_id,))
    return {}


# ---------- Projekte ----------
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


@app.get("/api/projects")
def list_projects(account: Account):
    with db.read() as c:
        return books.list_projects(c, account)


@app.post("/api/projects")
def create_project(_admin: Admin, name: Annotated[Name, Form()], files: list[UploadFile] = File([])):
    """Projekt anlegen, mit oder ohne Code. Den Code kann man jederzeit nachreichen oder erneuern."""
    found = _read_upload(files) if files else inventory.EMPTY
    project_id = db.new_id()
    with db.write() as c:
        c.execute("INSERT INTO projects VALUES (?, ?, ?, ?)", (project_id, name, db.now(), db.dumps(found)))
    return {"id": project_id}


@app.put("/api/projects/{project_id}/source")
def replace_source(project_id: Id, _admin: Admin, files: list[UploadFile] = File(...)):
    """Neuen Stand des Codes einlesen. Texte, Kommentare und Releases bleiben."""
    found = _read_upload(files)
    with db.write() as c:
        books.project_row(c, project_id)
        c.execute("UPDATE projects SET inventory = ? WHERE id = ?", (db.dumps(found), project_id))
    return {}


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: Id, _admin: Admin):
    with db.write() as c:
        books.project_row(c, project_id)
        c.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return {}


@app.get("/api/projects/{project_id}")
def get_project(project_id: Id, account: Account, if_none_match: Annotated[str | None, Header()] = None):
    """Ganzer Stand eines Projekts für dieses Konto. Die Oberfläche fragt regelmäßig nach, unverändert kommt nur 304."""
    with db.read() as c:
        body = db.dumps(books.state(c, account, project_id)).encode()
    etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
    headers = {"ETag": etag, "Cache-Control": "private, no-cache"}
    if if_none_match == etag:
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="application/json", headers=headers)


# ---------- Texte ----------
class TopicText(BaseModel):
    title: str = Field(max_length=120)
    text: str = Field(max_length=200_000)
    tables: list[dict] = Field([], max_length=50)
    rev: int = Field(ge=0)


@app.put("/api/projects/{project_id}/topics/{topic}")
async def save_topic(project_id: Id, topic: Key, body: TopicText, account: Account):
    def save():
        with db.write() as c:
            return books.save_topic(c, account, project_id, topic, body.title, body.text, body.tables, body.rev)
    saved = await run_in_threadpool(save)
    similar.index_later(project_id)
    return saved


class Draft(BaseModel):
    text: str = Field(max_length=200_000)


@app.post("/api/projects/{project_id}/topics/{topic}/hints")
async def topic_hints(project_id: Id, topic: Key, body: Draft, account: Account):
    """Schreibhilfe zum Text, wie er gerade im Eingabefeld steht. Gespeichert wird nichts."""
    return await similar.hints(account, project_id, topic, body.text)


class HintCheck(BaseModel):
    text: str = Field(max_length=200_000)                 # der Abschnitt, wie er gerade im Eingabefeld steht
    own: str = Field(min_length=1, max_length=20_000)     # der Absatz, um den es geht
    key: str = Field(pattern=r"^[0-9a-f]{32}$")           # Kennung des Hinweises


@app.post("/api/projects/{project_id}/topics/{topic}/hints/check")
async def check_hint(project_id: Id, topic: Key, body: HintCheck, account: Account):
    """Das große Modell prüft einen Hinweis und schlägt eine Lösung vor. Geändert wird nichts."""
    try:
        return await similar.check(account, project_id, topic, body.text, body.own, body.key)
    except LLM_ERRORS as exc:
        raise _llm_failed(exc, llm.settings()) from exc


class Paragraph(BaseModel):
    own: str = Field(min_length=1, max_length=20_000)


@app.post("/api/projects/{project_id}/topics/{topic}/rephrase")
async def rephrase(project_id: Id, topic: Key, body: Paragraph, account: Account):
    """Das große Modell formuliert einen Absatz klarer. Geändert wird nichts."""
    try:
        return await style.rephrase(account, project_id, topic, body.own)
    except LLM_ERRORS as exc:
        raise _llm_failed(exc, llm.settings()) from exc


class Term(BaseModel):
    word: str = Field(max_length=80)
    avoid: list[Annotated[str, StringConstraints(max_length=80)]] = Field([], max_length=20)


@app.put("/api/projects/{project_id}/terms/{term}")
def save_term(project_id: Id, term: Id, body: Term, account: Account):
    """Wortliste: welches Wort gilt und welche dafür nicht. Die Kennung wählt die Oberfläche."""
    with db.write() as c:
        style.save_term(c, account, project_id, term, body.word, body.avoid)
    return {}


@app.delete("/api/projects/{project_id}/terms/{term}")
def remove_term(project_id: Id, term: Id, account: Account):
    with db.write() as c:
        style.save_term(c, account, project_id, term, None, [])
    return {}


@app.put("/api/projects/{project_id}/topics/{topic}/hidden-hints/{key}")
def hide_hint(project_id: Id, topic: Key, key: Id, account: Account):
    with db.write() as c:
        similar.hide(c, account, project_id, topic, key)
    return {}


@app.delete("/api/projects/{project_id}/topics/{topic}/hidden-hints")
def show_hints(project_id: Id, topic: Key, account: Account):
    with db.write() as c:
        similar.hide(c, account, project_id, topic, None)
    return {}


def _llm_failed(exc: Exception, settings) -> HTTPException:
    return HTTPException(502, llm.error_text(exc, settings))


LLM_ERRORS = (httpx.HTTPError, llm.ApiKeyError, llm.LLMAnswerError)


@app.post("/api/projects/{project_id}/topics/{topic}/draft")
async def draft_topic(project_id: Id, topic: Key, account: Account):
    """Vorschlag der KI für einen Abschnitt. Gespeichert wird nichts, das entscheidet, wer schreibt."""
    def collect():
        with db.read() as c:
            book_id = books.book_of_topic(c, topic)
            books.require(c, account, project_id, book_id, books.EDIT)
            # Material ist die vollständige Dokumentation und der Code. Wer sie nicht lesen darf, bekommt sie auch nicht über die KI
            if books.levels(c, account, project_id).get(book_template.CORE_ID, 0) < books.COMMENT:
                raise HTTPException(403, "Die KI schreibt auf Grundlage der vollständigen Dokumentation. Dafür fehlt Ihnen das Leserecht.")
            project = books.project_row(c, project_id)
            book = books.working(c, project_id, book_id)
            core = None if book_id == book_template.CORE_ID else books.working(c, project_id, book_template.CORE_ID)
            terms = list(books.terms(c, project_id).values())
            hint = next(t["hint"] for t in links.flat(books.templates(c)[book_id]) if t["id"] == topic)
        now = next(t for t in links.flat(book) if t["id"] == topic)
        found = {"name": project["name"], "inventory": json.loads(project["inventory"])}
        return *llm.section_messages(found, book, now, hint, core, style.limit(now["type"]), terms), now.get("tables", [])
    messages, truncated, own = await run_in_threadpool(collect)
    settings = llm.settings()
    try:
        answer = await llm.ask("llm-write-section", messages, settings, topic=topic, truncated=truncated)
    except LLM_ERRORS as exc:
        raise _llm_failed(exc, settings) from exc
    # Tabellen aus der Antwort werden richtige Tabellen und stehen hinter den vorhandenen
    text, new = tables.from_markdown(answer["text"], len(own))
    return {**answer, "text": text, "tables": new, "truncated": truncated}


# ---------- Kommentare ----------
class NewComment(BaseModel):
    id: str = Field(pattern=r"^[0-9a-f]{32}$")
    topic: str = Field(pattern=r"^[a-z0-9-]{1,80}$")
    text: str = Field(min_length=1, max_length=2000)
    parent: str | None = Field(None, pattern=r"^[0-9a-f]{32}$")
    quote: str | None = Field(None, max_length=5000)
    before: str = Field("", max_length=80)
    after: str = Field("", max_length=80)
    start: int = Field(0, ge=0)


class CommentDone(BaseModel):
    done: bool


def _comment(c, account: dict, project_id: str, comment_id: str):
    row = c.execute("SELECT * FROM comments WHERE project = ? AND id = ?", (project_id, comment_id)).fetchone()
    if not row:
        raise books.NotFound("Diesen Kommentar gibt es nicht mehr.")
    books.require(c, account, project_id, books.book_of_topic(c, row["topic"]), books.COMMENT)
    return row


@app.post("/api/projects/{project_id}/comments")
def add_comment(project_id: Id, body: NewComment, account: Account):
    anchor = db.dumps({"quote": body.quote, "before": body.before, "after": body.after, "start": body.start}) if body.quote else None
    with db.write() as c:
        books.require(c, account, project_id, books.book_of_topic(c, body.topic), books.COMMENT)
        if body.parent and (_comment(c, account, project_id, body.parent)["topic"] != body.topic):
            raise books.NotFound("Der Kommentar gehört zu einem anderen Abschnitt.")
        if c.execute("SELECT 1 FROM comments WHERE id = ?", (body.id,)).fetchone():
            raise books.Conflict("Diesen Kommentar gibt es schon.")
        c.execute("INSERT INTO comments (id, project, topic, parent, text, who, at, anchor) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                  (body.id, project_id, body.topic, body.parent, body.text, account["id"], db.now(), anchor))
    return {}


@app.patch("/api/projects/{project_id}/comments/{comment_id}")
def finish_comment(project_id: Id, comment_id: Id, body: CommentDone, account: Account):
    with db.write() as c:
        _comment(c, account, project_id, comment_id)
        c.execute("UPDATE comments SET done = ? WHERE id = ?", (int(body.done), comment_id))
    return {}


@app.delete("/api/projects/{project_id}/comments/{comment_id}")
def delete_comment(project_id: Id, comment_id: Id, account: Account):
    """Nur eigene, und nur solange niemand geantwortet hat."""
    with db.write() as c:
        row = _comment(c, account, project_id, comment_id)
        if row["who"] != account["id"]:
            raise HTTPException(403, "Löschen kann nur, wer den Kommentar geschrieben hat.")
        if c.execute("SELECT 1 FROM comments WHERE parent = ?", (comment_id,)).fetchone():
            raise books.Conflict("Auf diesen Kommentar gibt es schon eine Antwort.")
        c.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    return {}


# ---------- Deckblatt ----------
Picture = Annotated[str, StringConstraints(pattern=r"^(none|[0-9a-f]{32})?$")]


class Hide(BaseModel):
    release: bool = False
    audience: bool = False


class CoverSettings(BaseModel):
    title: str = Field("", max_length=120)
    subtitle: str = Field("", max_length=160)
    org: str = Field("", max_length=80)
    contact: str = Field("", max_length=80)
    level: str = Field("", max_length=40)
    text: str = Field("", max_length=400)
    image: Picture = ""
    logo: Picture = ""
    hide: Hide = Hide()


class Cover(BaseModel):
    settings: CoverSettings
    rev: int = Field(ge=0)


@app.put("/api/projects/{project_id}/books/{book}/cover")
def save_cover(project_id: Id, book: Key, body: Cover, account: Account):
    # Nur was vom Standard abweicht, damit ein unverändertes Deckblatt auch als unverändert gilt
    settings = body.settings.model_dump(exclude_defaults=True)
    with db.write() as c:
        return books.save_cover(c, account, project_id, book, settings, body.rev)


@app.post("/api/projects/{project_id}/books/{book}/images")
def add_image(project_id: Id, book: Key, account: Account, file: UploadFile = File(...)):
    data = file.file.read(books.MAX_IMAGE + 1)
    if len(data) > books.MAX_IMAGE:
        raise HTTPException(413, f"Bilder dürfen höchstens {books.MAX_IMAGE // 1024 // 1024} MB groß sein.")
    if not books.image_type(data):
        raise HTTPException(400, "Möglich sind PNG, JPG und WebP.")
    with db.write() as c:
        books.require(c, account, project_id, book, books.EDIT)
        books.project_row(c, project_id)
        return {"id": books.add_image(c, project_id, book, data)}


@app.get("/api/projects/{project_id}/books/{book}/images/{image}")
def get_image(project_id: Id, book: Key, image: Id, account: Account):
    with db.read() as c:
        data, kind = books.image(c, account, project_id, book, image)
    return Response(data, media_type=kind, headers={"Cache-Control": "private, max-age=86400"})   # der Inhalt zu einer id ändert sich nie


# ---------- Releases, Export, Chat ----------
FileName = Annotated[str, StringConstraints(pattern=r"^[\w. -]{0,80}$")]


class Brand(BaseModel):
    """Was gerade in static/design/marke.js steht. Dateien gelten nur, wenn es sie in static/design/bilder gibt."""
    name: str = Field("docsi-F14", max_length=80)
    logo: FileName = ""
    image: FileName = "einstieg.jpg"


class NewRelease(BaseModel):
    note: str = Field("", max_length=200)
    stand: str | None = Field(None, pattern=r"^[0-9a-f]{32}$")
    brand: Brand = Brand()


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=20_000)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    history: list[Turn] = Field([], max_length=12)
    release: str | None = Field(None, pattern=r"^[0-9a-f]{32}$")


@app.post("/api/projects/{project_id}/books/{book}/releases")
def create_release(project_id: Id, book: Key, body: NewRelease, account: Account):
    with db.write() as c:
        return books.freeze(c, account, project_id, book, body.note.strip(), body.brand.model_dump(), body.stand)


@app.get("/api/projects/{project_id}/books/{book}/changes")
def review_changes(project_id: Id, book: Key, account: Account):
    """Working Version gegen das letzte Release, zum Prüfen vor dem Einfrieren."""
    with db.read() as c:
        return books.review(c, account, project_id, book)


@app.get("/api/projects/{project_id}/releases/{release}")
def get_release(project_id: Id, release: Id, account: Account):
    with db.read() as c:
        return books.release(c, account, project_id, release)


def _book_or_release(c, account: dict, project_id: str, book: str, release: str | None) -> tuple[dict, str, dict | None]:
    """Inhalt genau eines Buchs, nach Prüfung der Rechte: (Buch, Fassung, Release)."""
    if release:
        found = books.release(c, account, project_id, release)
        if found["book"] != book:
            raise books.NotFound("Das Release gehört zu einem anderen Buch.")
        return found["content"], f"Release {found['n']}", found
    books.require(c, account, project_id, book, books.COMMENT)
    books.project_row(c, project_id)
    return books.working(c, project_id, book), "Working Version", None


@app.get("/api/projects/{project_id}/books/{book}/export")
def export(project_id: Id, book: Key, account: Account, release: str | None = None, reference: bool = False):
    """Ein Buch als Sphinx-Projekt. Die Referenz aus dem Code gibt es nur zur vollständigen Dokumentation."""
    with db.read() as c:
        content, version, frozen = _book_or_release(c, account, project_id, book, release)
        project = books.project_row(c, project_id)
        front = books.front(c, project_id, book, content, frozen)
        found = None
        if reference:
            books.require(c, account, project_id, book_template.CORE_ID, books.COMMENT)
            found = json.loads(project["inventory"]) if book == book_template.CORE_ID else None
    plain = f"{project['name']}-{content['title']}-{version}".translate(str.maketrans(dict(zip("äöüÄÖÜß", ("ae", "oe", "ue", "Ae", "Oe", "Ue", "ss")))))
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", plain).strip("-.")
    return Response(sphinx_export.build_zip(project["name"], content, version, front, frozen and frozen["changes"], found if found and found["modules"] else None),
                    media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}.zip"'})


@app.post("/api/projects/{project_id}/books/{book}/chat")
async def chat(project_id: Id, book: Key, body: Question, account: Account):
    """Frage zu genau einem Buch. An die KI geht nur dessen Inhalt, den der Server nach der Rechteprüfung selbst liest."""
    def collect():
        with db.read() as c:
            content, version, frozen = _book_or_release(c, account, project_id, book, body.release)
        return llm.chat_messages(content, version, changes.as_text(frozen["changes"]) if frozen else None,
                                 [t.model_dump() for t in body.history], body.question)
    messages, truncated = await run_in_threadpool(collect)
    settings = llm.settings()
    try:
        return {**await llm.ask("llm-book-chat", messages, settings, book=book, truncated=truncated), "truncated": truncated}
    except LLM_ERRORS as exc:
        raise _llm_failed(exc, settings) from exc


# ---------- Status ----------
@app.get("/healthz")
def healthz():
    """Leichter Lebenszeichen-Check für Kubernetes (prüft die KI nicht)."""
    return {"status": "ok"}


@app.get("/api/health")
async def health(_account: Account):
    return {"app": "ok", "version": VERSION, "build": BUILD, "tracing": tracing.enabled(), "embed": await similar.status(), "embed_model": llm.embed_model(), **await llm.check(llm.settings())}


@app.get("/api/release-notes")
def release_notes(_account: Account):
    return {"version": VERSION, "markdown": (HERE / "RELEASE_NOTES.md").read_text(encoding="utf-8")}


# ---------- Oberfläche ----------
CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'none'")


@app.middleware("http")
async def protect(request: Request, call_next):
    """Schreibende Aufrufe nur aus der eigenen Oberfläche: Fremde Seiten können diesen Header nicht setzen."""
    if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD") and request.headers.get("x-docsi") != "1":
        return JSONResponse({"detail": "Aufruf nicht erlaubt."}, status_code=403)
    response = await call_next(request)
    response.headers.update({"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin"})
    # Oberflächen-Dateien immer neu prüfen, damit nach einem Update kein alter Stand gemischt wird. API-Antworten nie zwischenspeichern
    response.headers.setdefault("Cache-Control", "no-store" if request.url.path.startswith("/api/") else "no-cache")
    return response


app.mount("/", StaticFiles(directory=HERE / "static", html=True), name="static")
