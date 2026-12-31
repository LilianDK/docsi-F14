"""Begriffsmodell: lesen je Buch, Begriffe und Beziehungen pflegen, Datei einlesen."""
from typing import Annotated, Literal

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi import Path as PathParam
from pydantic import BaseModel, Field

import concepts
import database as db
from api.common import Account, Id, Key
from concepts import Slug as Known

router = APIRouter()
Slug = Annotated[str, PathParam(pattern=r"^[a-z0-9-]{1,60}$")]


@router.get("/api/projects/{project_id}/books/{book}/concepts")
def get_concepts(project_id: Id, book: Key, account: Account):
    with db.read() as c:
        return concepts.read(c, account, project_id, book)


class Saved(BaseModel):
    rev: int = Field(ge=0)  # Stand, auf dem die Änderung beruht


class SavedKind(Saved, concepts.Kind):
    pass


class SavedVerb(Saved, concepts.Verb):
    pass


class SavedConcept(Saved, concepts.Concept):
    pass


class SavedLink(Saved, concepts.Link):
    pass


def _save(project_id: str, sort: str, key: str, body, account: dict) -> dict:
    plain = concepts.MODELS[sort].model_validate(body.model_dump(exclude={"rev"}))
    with db.write() as c:
        return concepts.save(c, account, project_id, sort, key, plain, body.rev)


@router.put("/api/projects/{project_id}/concepts/kind/{key}")
def save_kind(project_id: Id, key: Slug, body: SavedKind, account: Account):
    return _save(project_id, "kind", key, body, account)


@router.put("/api/projects/{project_id}/concepts/verb/{key}")
def save_verb(project_id: Id, key: Slug, body: SavedVerb, account: Account):
    return _save(project_id, "verb", key, body, account)


@router.put("/api/projects/{project_id}/concepts/concept/{key}")
def save_concept(project_id: Id, key: Slug, body: SavedConcept, account: Account):
    return _save(project_id, "concept", key, body, account)


@router.put("/api/projects/{project_id}/concepts/link/{key}")
def save_link(project_id: Id, key: Slug, body: SavedLink, account: Account):
    return _save(project_id, "link", key, body, account)


@router.delete("/api/projects/{project_id}/concepts/{sort}/{key}")
def remove(project_id: Id, sort: Literal["kind", "verb", "concept", "link"], key: Slug, account: Account):
    with db.write() as c:
        concepts.remove(c, account, project_id, sort, key)
    return {}


class Confirmed(BaseModel):
    concepts: list[Known] = Field([], max_length=2000)  # Kennungen der Begriffe, die bestätigt werden
    links: list[Known] = Field([], max_length=5000)  # Kennungen der Beziehungen, die bestätigt werden


@router.post("/api/projects/{project_id}/concepts/confirm")
def confirm(project_id: Id, body: Confirmed, account: Account):
    with db.write() as c:
        concepts.confirm(c, account, project_id, body.concepts, body.links)
    return {}


class InBook(BaseModel):
    show: bool | None = None  # im Buch zeigen oder ausblenden, None = wie von selbst
    notes: dict[str, Annotated[str, Field(max_length=600)]] = Field({}, max_length=20)  # eigene Erklärung für dieses Buch, je Sprache


@router.put("/api/projects/{project_id}/books/{book}/concepts/{concept}")
def in_book(project_id: Id, book: Key, concept: Slug, body: InBook, account: Account):
    with db.write() as c:
        concepts.in_book(c, account, project_id, concept, book, body.show, {k: v.strip() for k, v in body.notes.items()})
    return {}


@router.post("/api/projects/{project_id}/concepts/file")
def load(project_id: Id, account: Account, file: UploadFile = File(...)):
    raw = file.file.read(concepts.MAX_FILE + 1)
    if len(raw) > concepts.MAX_FILE:
        raise HTTPException(413, "Die Datei ist größer als 10 MB.")
    try:
        with db.write() as c:
            return concepts.load(c, account, project_id, concepts.parse(raw))
    except concepts.FileError as exc:
        raise HTTPException(400, str(exc)) from None
