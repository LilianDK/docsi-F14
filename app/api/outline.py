"""Aufbau eines Buchs ändern: Kapitel und Abschnitte hinzufügen, umordnen, herausnehmen."""
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

import database as db
import outline
from api.common import Account, Id, Key

router = APIRouter()


class Section(BaseModel):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,80}$")]
    type: Literal[outline.TYPES]
    title: str = Field("", max_length=120)


class Chapter(Section):
    sections: list[Section] = Field([], max_length=outline.MOST)


class Outline(BaseModel):
    tree: list[Chapter] = Field(max_length=outline.MOST)
    rev: int = Field(ge=0)


@router.put("/api/projects/{project_id}/books/{book}/outline")
def save_outline(project_id: Id, book: Key, body: Outline, account: Account):
    """Liefert {rev, out, extras}. Herausgenommenes bleibt mit Text und Kommentaren gespeichert."""
    with db.write() as c:
        return outline.save(c, account, project_id, book, body.model_dump()["tree"], body.rev)
