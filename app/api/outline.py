"""Aufbau eines Buchs ändern: Kapitel und Abschnitte hinzufügen, umordnen, herausnehmen."""
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

import database as db
import outline
from api.common import Account, Id, Key

router = APIRouter()


class Section(BaseModel):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,80}$")]  # Kennung des Abschnitts
    type: Literal[outline.TYPES]  # Art des Abschnitts, siehe outline.TYPES
    title: str = Field("", max_length=120)  # Überschrift, zählt nur bei neuen eigenen Abschnitten


class Chapter(Section):
    sections: list[Section] = Field([], max_length=outline.MOST)  # Unterkapitel in ihrer Reihenfolge


class Outline(BaseModel):
    tree: list[Chapter] = Field(max_length=outline.MOST)  # Kapitel in ihrer Reihenfolge
    rev: int = Field(ge=0)  # Stand, auf dem die Änderung beruht


@router.put("/api/projects/{project_id}/books/{book}/outline")
def save_outline(project_id: Id, book: Key, body: Outline, account: Account):
    """Liefert {rev, out, extras}. Herausgenommenes bleibt mit Text und Kommentaren gespeichert."""
    with db.write() as c:
        return outline.save(c, account, project_id, book, body.model_dump()["tree"], body.rev)
