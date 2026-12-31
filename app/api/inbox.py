"""Eingang: Ergebnisse von bloodhound annehmen, prüfen und an Stellen der Working Version verweisen."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

import books
import database as db
import inbox
import llm
import vectors
from api.common import LLM_ERRORS, Account, Admin, Id, Name, llm_failed

router = APIRouter()


# ---------- Für bloodhound, mit eigenem Schlüssel statt Anmeldung. Antwortet nie mit Inhalten ----------
def _sender(authorization: Annotated[str | None, Header()] = None) -> dict:
    return inbox.sender(authorization)


Sender = Annotated[dict, Depends(_sender)]


class Meeting(BaseModel):
    source: str = Field(min_length=1, max_length=300)   # Dateiname in bloodhound
    title: str = Field("", max_length=300)  # Titel der Besprechung


class Result(BaseModel):
    id: str = Field(min_length=1, max_length=80)  # Kennung des Ergebnisses in bloodhound
    term: Literal[tuple(inbox.KINDS)]  # Art des Ergebnisses, siehe inbox.KINDS
    text: str = Field(min_length=1, max_length=4000)  # Aussage des Ergebnisses
    quote: str = Field("", max_length=4000)  # Stelle im Protokoll, aus der es stammt
    topic: str = Field("", max_length=300)  # Thema in bloodhound
    date: str = Field("", pattern=r"^(\d{4}-\d\d-\d\d)?$")  # Datum als JJJJ-MM-TT
    warning: str = Field("", max_length=1000)   # bloodhound hat einen Widerspruch zu einer anderen Besprechung gefunden


class Delivery(BaseModel):
    meeting: Meeting  # Besprechung, aus der die Ergebnisse stammen
    items: list[Result] = Field(min_length=1, max_length=200)  # Ergebnisse, die eingeliefert werden
    current: list[Annotated[str, Field(max_length=80)]] = Field([], max_length=2000)   # alle Kennungen, die es in dieser Besprechung gerade gibt


@router.get("/api/intake")
def intake_projects(sender: Sender):
    """In welche Projekte dieser Schlüssel einliefern darf."""
    return {"projects": sender["projects"]}


@router.post("/api/intake/{project_id}")
async def intake(project_id: Id, body: Delivery, sender: Sender):
    if project_id not in {p["id"] for p in sender["projects"]}:
        raise books.NotFound("Dieser Schlüssel darf in dieses Projekt nichts einliefern.")

    def save():
        with db.write() as c:
            return inbox.receive(c, project_id, body.meeting.model_dump(), [i.model_dump() for i in body.items], body.current)
    count = await run_in_threadpool(save)
    inbox.search_later(project_id)
    return count


# ---------- Schlüssel (nur Administratoren) ----------
class NewKey(BaseModel):
    name: Name  # Name, an dem der Schlüssel zu erkennen ist


class Allowed(BaseModel):
    on: bool  # darf in dieses Projekt einliefern


@router.post("/api/projects/{project_id}/inbox-keys")
def create_key(project_id: Id, body: NewKey, _admin: Admin):
    with db.write() as c:
        return inbox.new_key(c, body.name, project_id)


@router.put("/api/projects/{project_id}/inbox-keys/{key_id}")
def allow_key(project_id: Id, key_id: Id, body: Allowed, _admin: Admin):
    with db.write() as c:
        inbox.allow(c, key_id, project_id, body.on)
    return {}


@router.delete("/api/inbox-keys/{key_id}")
def delete_key(key_id: Id, _admin: Admin):
    with db.write() as c:
        c.execute("DELETE FROM inbox_keys WHERE id = ?", (key_id,))
    return {}


# ---------- Eingang ----------
@router.get("/api/projects/{project_id}/inbox")
async def get_inbox(project_id: Id, account: Account):
    def look():
        with db.read() as c:
            return inbox.read(c, account, project_id)
    found = await run_in_threadpool(look)
    if any(e["search"] == "waiting" and e["status"] == "open" for e in found["entries"]):
        inbox.search_later(project_id)   # nach einem Neustart geht die Suche hier weiter
    return found


@router.get("/api/projects/{project_id}/references")
def get_references(project_id: Id, account: Account):
    """Verweise auf Besprechungen, nur für die Working Version."""
    with db.read() as c:
        return inbox.references(c, account, project_id)


class Decision(BaseModel):
    status: Literal["open", "done", "rejected"] | None = None  # wieder offen, erledigt oder abgelehnt, None = unverändert
    news: bool | None = None   # eine geänderte Fassung übernehmen oder den Hinweis darauf schließen


@router.patch("/api/projects/{project_id}/inbox/{entry_id}")
async def decide(project_id: Id, entry_id: Id, body: Decision, account: Account):
    def save():
        with db.write() as c:
            if body.news is not None:
                inbox.news(c, account, project_id, entry_id, body.news)
            if body.status:
                inbox.decide(c, account, project_id, entry_id, body.status)
    await run_in_threadpool(save)
    inbox.search_later(project_id)
    return {}


@router.post("/api/projects/{project_id}/inbox/{entry_id}/search")
async def search(project_id: Id, entry_id: Id, account: Account):
    def reset():
        with db.write() as c:
            inbox.decide(c, account, project_id, entry_id, "open")
            inbox.search_again(c, entry_id)
    await run_in_threadpool(reset)
    inbox.search_later(project_id)
    return {}


class Target(BaseModel):
    topic: str = Field(pattern=r"^[a-z0-9-]{1,80}$")  # Abschnitt, in den das Ergebnis kommt


class Paragraph(Target):
    text: Annotated[str, Field(max_length=20_000, pattern=r"\S")]  # Absatz, der ans Ende des Abschnitts kommt


@router.post("/api/projects/{project_id}/inbox/{entry_id}/wording")
async def wording(project_id: Id, entry_id: Id, body: Target, account: Account):
    """Die KI formuliert das Ergebnis für die Dokumentation. Geändert wird nichts."""
    try:
        return await inbox.wording(account, project_id, entry_id, body.topic)
    except LLM_ERRORS as exc:
        raise llm_failed(exc, llm.settings()) from exc


@router.post("/api/projects/{project_id}/inbox/{entry_id}/take")
async def take(project_id: Id, entry_id: Id, body: Paragraph, account: Account):
    def save():
        with db.write() as c:
            inbox.take(c, account, project_id, entry_id, body.topic, body.text)
    await run_in_threadpool(save)
    vectors.index_later(project_id)
    return {}


class Mark(BaseModel):
    status: Literal["confirmed", "dropped"]  # Verweis bestätigen oder entfernen


class Change(BaseModel):
    text: Annotated[str, Field(max_length=20_000, pattern=r"\S")]  # neuer Text der betroffenen Stelle


@router.patch("/api/projects/{project_id}/references/{spot_id}")
def mark(project_id: Id, spot_id: Id, body: Mark, account: Account):
    with db.write() as c:
        inbox.mark(c, account, project_id, spot_id, body.status)
    return {}


@router.post("/api/projects/{project_id}/references/{spot_id}/apply")
async def apply(project_id: Id, spot_id: Id, body: Change, account: Account):
    def save():
        with db.write() as c:
            inbox.apply(c, account, project_id, spot_id, body.text)
    await run_in_threadpool(save)
    vectors.index_later(project_id)
    return {}
