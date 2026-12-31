"""Schreiben: Texte, Schreibhilfe, Wortliste und Entwürfe der KI."""
import json
from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, StringConstraints

import book_template
import books
import database as db
import links
import llm
import similar
import style
import tables
import vectors
from api.common import LLM_ERRORS, Account, Id, Key, llm_failed

MAX_TEXT = 200_000   # Zeichen je Abschnitt, steht auch in static/js/store.js
router = APIRouter()


class TopicText(BaseModel):
    title: str = Field(max_length=120)  # eigene Überschrift, leer = wie in der Vorlage
    text: str = Field(max_length=MAX_TEXT)  # Text des Abschnitts
    tables: list[dict] = Field([], max_length=50)  # Tabellen des Abschnitts, siehe tables.py
    rev: int = Field(ge=0)  # Stand, auf dem die Änderung beruht


@router.put("/api/projects/{project_id}/topics/{topic}")
async def save_topic(project_id: Id, topic: Key, body: TopicText, account: Account):
    def save():
        with db.write() as c:
            return books.save_topic(c, account, project_id, topic, body.title, body.text, body.tables, body.rev)
    saved = await run_in_threadpool(save)
    vectors.index_later(project_id)
    return saved


class Draft(BaseModel):
    text: str = Field(max_length=MAX_TEXT)  # Text des Abschnitts, der noch nicht gespeichert ist


@router.post("/api/projects/{project_id}/topics/{topic}/hints")
async def topic_hints(project_id: Id, topic: Key, body: Draft, account: Account):
    """Schreibhilfe zum Text, wie er gerade im Eingabefeld steht. Gespeichert wird nichts."""
    return await similar.hints(account, project_id, topic, body.text)


class HintCheck(BaseModel):
    text: str = Field(max_length=MAX_TEXT)                 # der Abschnitt, wie er gerade im Eingabefeld steht
    own: str = Field(min_length=1, max_length=20_000)     # der Absatz, um den es geht
    key: str = Field(pattern=r"^[0-9a-f]{32}$")           # Kennung des Hinweises


@router.post("/api/projects/{project_id}/topics/{topic}/hints/check")
async def check_hint(project_id: Id, topic: Key, body: HintCheck, account: Account):
    """Das große Modell prüft einen Hinweis und schlägt eine Lösung vor. Geändert wird nichts."""
    try:
        return await similar.check(account, project_id, topic, body.text, body.own, body.key)
    except LLM_ERRORS as exc:
        raise llm_failed(exc, llm.settings()) from exc


class Paragraph(BaseModel):
    own: str = Field(min_length=1, max_length=20_000)  # Absatz, den die KI klarer formulieren soll


@router.post("/api/projects/{project_id}/topics/{topic}/rephrase")
async def rephrase(project_id: Id, topic: Key, body: Paragraph, account: Account):
    """Das große Modell formuliert einen Absatz klarer. Geändert wird nichts."""
    try:
        return await style.rephrase(account, project_id, topic, body.own)
    except LLM_ERRORS as exc:
        raise llm_failed(exc, llm.settings()) from exc


class Term(BaseModel):
    word: str = Field(max_length=80)  # Wort, das gilt
    avoid: list[Annotated[str, StringConstraints(max_length=80)]] = Field([], max_length=20)  # Wörter, die man dafür nicht schreiben soll
    short: str = Field("", max_length=20)  # Kurzform fürs Abkürzungsverzeichnis
    note: str = Field("", max_length=300)  # Erklärung des Worts


@router.put("/api/projects/{project_id}/terms/{term}")
def save_term(project_id: Id, term: Id, body: Term, account: Account):
    """Wortliste: welches Wort gilt und welche dafür nicht. Die Kennung wählt die Oberfläche."""
    with db.write() as c:
        style.save_term(c, account, project_id, term, body.word, body.avoid, body.short, body.note)
    return {}


@router.delete("/api/projects/{project_id}/terms/{term}")
def remove_term(project_id: Id, term: Id, account: Account):
    with db.write() as c:
        style.save_term(c, account, project_id, term, None)
    return {}


@router.put("/api/projects/{project_id}/topics/{topic}/hidden-hints/{key}")
def hide_hint(project_id: Id, topic: Key, key: Id, account: Account):
    with db.write() as c:
        similar.hide(c, account, project_id, topic, key)
    return {}


@router.delete("/api/projects/{project_id}/topics/{topic}/hidden-hints")
def show_hints(project_id: Id, topic: Key, account: Account):
    with db.write() as c:
        similar.hide(c, account, project_id, topic, None)
    return {}


@router.post("/api/projects/{project_id}/topics/{topic}/draft")
async def draft_topic(project_id: Id, topic: Key, account: Account):
    """Vorschlag der KI für einen Abschnitt. Gespeichert wird nichts, das entscheidet, wer schreibt."""
    settings = llm.settings()
    room = await llm.room(settings)

    def collect():
        with db.read() as c:
            book_id = books.book_of_topic(c, project_id, topic)
            books.require(c, account, project_id, book_id, books.EDIT)
            # Material ist die vollständige Dokumentation und der Code. Wer sie nicht lesen darf, bekommt sie auch nicht über die KI
            if books.levels(c, account, project_id).get(book_template.CORE_ID, 0) < books.COMMENT:
                raise HTTPException(403, "Die KI schreibt auf Grundlage der vollständigen Dokumentation. Dafür fehlt Ihnen das Leserecht.")
            project = books.project_row(c, project_id)
            book = books.working(c, project_id, book_id)
            core = None if book_id == book_template.CORE_ID else books.working(c, project_id, book_template.CORE_ID)
            terms = books.vocabulary(c, project_id)
            hint = next(t["hint"] for t in links.flat(books.templates(c, project_id)[book_id]) if t["id"] == topic)
        now = next(t for t in links.flat(book) if t["id"] == topic)
        found = {"name": project["name"], "inventory": json.loads(project["inventory"])}
        return *llm.section_messages(found, book, now, hint, core, style.limit(now["type"]), terms, room), now.get("tables", [])
    messages, truncated, own = await run_in_threadpool(collect)
    try:
        answer = await llm.ask("llm-write-section", messages, settings, topic=topic, truncated=truncated)
    except LLM_ERRORS as exc:
        raise llm_failed(exc, settings) from exc
    # Tabellen aus der Antwort werden richtige Tabellen und stehen hinter den vorhandenen
    text, new = tables.from_markdown(answer["text"], len(own))
    return {**answer, "text": text, "tables": new, "truncated": truncated}
