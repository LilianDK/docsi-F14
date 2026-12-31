"""Bücher übersetzen, Übersetzungen lesen, verbessern und bestätigen."""
from typing import Annotated

from fastapi import APIRouter
from fastapi import Path as PathParam
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

import database as db
import translate
from api.common import Account, Id, Key

router = APIRouter(prefix="/api/projects/{project_id}/books/{book}/translations/{lang}")
Lang = Annotated[str, PathParam(pattern=r"^[a-z]{2}$")]
Text = Annotated[str, Field(max_length=translate.MOST, pattern=r"\S")]


@router.get("")
def overview(project_id: Id, book: Key, lang: Lang, account: Account):
    with db.read() as c:
        return translate.overview(c, account, project_id, book, lang)


@router.post("")
async def start(project_id: Id, book: Key, lang: Lang, account: Account):
    """Die KI übersetzt im Hintergrund alles, was noch fehlt."""
    def order():
        with db.write() as c:
            translate.start(c, account, project_id, book, lang)
    await run_in_threadpool(order)
    translate.later(project_id)
    return {}


@router.delete("")
def stop(project_id: Id, book: Key, lang: Lang, account: Account):
    """Anhalten. Was übersetzt ist, bleibt."""
    with db.write() as c:
        translate.stop(c, account, project_id, book, lang)
    return {}


@router.get("/book")
def read(project_id: Id, book: Key, lang: Lang, account: Account):
    with db.read() as c:
        return translate.read(c, account, project_id, book, lang)


@router.get("/topics/{topic}")
def topic(project_id: Id, book: Key, lang: Lang, topic: Key, account: Account):
    with db.read() as c:
        return translate.topic(c, account, project_id, book, lang, topic)


class Change(BaseModel):
    text: Text  # von Hand geschriebene Übersetzung


@router.put("/texts/{piece}")
def save(project_id: Id, book: Key, lang: Lang, piece: Id, body: Change, account: Account):
    with db.write() as c:
        translate.save(c, account, project_id, book, lang, piece, body.text.strip())
    return {}


@router.delete("/texts/{piece}")
async def again(project_id: Id, book: Key, lang: Lang, piece: Id, account: Account):
    """Verwerfen und neu schreiben lassen."""
    def drop():
        with db.write() as c:
            translate.again(c, account, project_id, book, lang, piece)
    await run_in_threadpool(drop)
    translate.later(project_id)
    return {}


class Checked(BaseModel):
    texts: dict[Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")], Text] = Field(max_length=2000)  # geprüfte Übersetzungen: Kennung des Originals -> gelesener Text


@router.post("/checked")
def checked(project_id: Id, book: Key, lang: Lang, body: Checked, account: Account):
    """Bestätigt genau den Wortlaut, den die Person gesehen hat."""
    with db.write() as c:
        translate.checked(c, account, project_id, book, lang, body.texts)
    return {}
