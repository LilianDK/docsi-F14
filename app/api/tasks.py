"""Initial befüllen und Aufgaben für die Bücher der Zielgruppen."""
from typing import Annotated, Literal

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

import database as db
import fill
import llm
import tasks
import vectors
from api.common import LLM_ERRORS, Account, Id, Key, llm_failed

router = APIRouter()
Topic = Annotated[str, Field(pattern=r"^[a-z0-9-]{1,80}$")]
Text = Annotated[str, Field(max_length=20_000, pattern=r"\S")]


@router.get("/api/projects/{project_id}/books/{book}/fill")
def overview(project_id: Id, book: Key, account: Account):
    with db.read() as c:
        return fill.overview(c, account, project_id, book)


class Order(BaseModel):
    topics: list[Topic] = Field(min_length=1, max_length=400)  # Abschnitte, die die KI befüllen soll


@router.post("/api/projects/{project_id}/books/{book}/fill")
async def start(project_id: Id, book: Key, body: Order, account: Account):
    """Die KI schreibt im Hintergrund. Nur leere Abschnitte, vorhandener Text bleibt."""
    def order():
        with db.write() as c:
            fill.start(c, account, project_id, book, body.topics)
    await run_in_threadpool(order)
    fill.later(project_id)
    return {}


@router.delete("/api/projects/{project_id}/books/{book}/fill")
def stop(project_id: Id, book: Key, account: Account):
    with db.write() as c:
        fill.stop(c, account, project_id, book)
    return {}


@router.put("/api/projects/{project_id}/topics/{topic}/checked")
def checked(project_id: Id, topic: Key, account: Account):
    with db.write() as c:
        fill.checked(c, account, project_id, topic)
    return {}


@router.get("/api/projects/{project_id}/tasks")
def read(project_id: Id, account: Account):
    with db.read() as c:
        return tasks.read(c, account, project_id)


class Decision(BaseModel):
    status: Literal["done", "ignored"]  # schon angepasst oder betrifft das Buch nicht
    reason: str = Field("", max_length=500)  # Begründung, warum es das Buch nicht betrifft


@router.patch("/api/projects/{project_id}/tasks/{task}")
def decide(project_id: Id, task: Id, body: Decision, account: Account):
    with db.write() as c:
        tasks.decide(c, account, project_id, task, body.status, body.reason.strip())
    return {}


class Change(BaseModel):
    text: Text  # neuer Text der betroffenen Stelle


@router.post("/api/projects/{project_id}/tasks/{task}/apply")
async def apply(project_id: Id, task: Id, body: Change, account: Account):
    def save():
        with db.write() as c:
            tasks.apply(c, account, project_id, task, body.text)
    await run_in_threadpool(save)
    vectors.index_later(project_id)
    return {}


class Target(BaseModel):
    topic: Topic  # Abschnitt, in den die Änderung kommt


class Paragraph(Target):
    text: Text  # Absatz, der ans Ende des Abschnitts kommt


@router.post("/api/projects/{project_id}/tasks/{task}/take")
async def take(project_id: Id, task: Id, body: Paragraph, account: Account):
    def save():
        with db.write() as c:
            tasks.take(c, account, project_id, task, body.topic, body.text)
    await run_in_threadpool(save)
    vectors.index_later(project_id)
    return {}


@router.post("/api/projects/{project_id}/tasks/{task}/wording")
async def wording(project_id: Id, task: Id, body: Target, account: Account):
    """Die KI formuliert die Änderung für die Zielgruppe. Geändert wird nichts."""
    try:
        return await tasks.wording(account, project_id, task, body.topic)
    except LLM_ERRORS as exc:
        raise llm_failed(exc, llm.settings()) from exc
