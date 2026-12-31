"""Neue Begriffe im Eingang: aufnehmen, einem Begriff zuordnen oder ignorieren."""
from typing import Annotated

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, StringConstraints

import concepts
import database as db
import new_terms
import vectors
from api.common import Account, Id

router = APIRouter()


@router.get("/api/projects/{project_id}/new-terms")
async def get_terms(project_id: Id, account: Account):
    def look():
        with db.read() as c:
            return new_terms.read(c, account, project_id), new_terms.searched(c, project_id)
    found, searched = await run_in_threadpool(look)
    if not searched:   # Projekt von vor dieser Funktion: einmal ohne Speichern anstoßen
        vectors.index_later(project_id)
    return found


class NewConcept(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]  # Name des neuen Begriffs
    kind: concepts.Slug  # Art des Begriffs
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)] = ""  # Erklärung des Begriffs


@router.post("/api/projects/{project_id}/new-terms/{hint_id}/add")
def add_term(project_id: Id, hint_id: Id, body: NewConcept, account: Account):
    with db.write() as c:
        return {"id": new_terms.add(c, account, project_id, hint_id, body.name, body.kind, body.note)}


class Same(BaseModel):
    concept: concepts.Slug  # vorhandener Begriff, für den das Wort auch steht


@router.post("/api/projects/{project_id}/new-terms/{hint_id}/join")
def join_term(project_id: Id, hint_id: Id, body: Same, account: Account):
    with db.write() as c:
        new_terms.join(c, account, project_id, hint_id, body.concept)
    return {}


class Ignored(BaseModel):
    ids: list[Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]] = Field(min_length=1, max_length=500)  # Kennungen der Hinweise, die niemand braucht


@router.post("/api/projects/{project_id}/new-terms/ignore")
def ignore_terms(project_id: Id, body: Ignored, account: Account):
    with db.write() as c:
        new_terms.ignore(c, account, project_id, body.ids)
    return {}
