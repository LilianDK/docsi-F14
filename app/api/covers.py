"""Deckblätter und Bilder, auch die im Text."""
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field, StringConstraints

import books
import database as db
import figures
from api.common import Account, Id, Key

router = APIRouter()


Picture = Annotated[str, StringConstraints(pattern=r"^(none|[0-9a-f]{32})?$")]


class Hide(BaseModel):
    release: bool = False  # Stand auf dem Deckblatt weglassen
    audience: bool = False  # Zielgruppe auf dem Deckblatt weglassen


class CoverSettings(BaseModel):
    title: str = Field("", max_length=120)  # Titel auf dem Deckblatt
    subtitle: str = Field("", max_length=160)  # Untertitel
    org: str = Field("", max_length=80)  # Organisation
    contact: str = Field("", max_length=80)  # Ansprechpartner
    level: str = Field("", max_length=40)  # Vertraulichkeit
    text: str = Field("", max_length=400)  # kurzer Text auf dem Deckblatt
    image: Picture = ""  # Bild, leer = Standard, "none" = ohne, sonst Kennung
    logo: Picture = ""  # Logo, leer = Standard, "none" = ohne, sonst Kennung
    hide: Hide = Hide()  # Angaben, die auf dem Deckblatt fehlen sollen


class Cover(BaseModel):
    settings: CoverSettings  # Angaben auf dem Deckblatt
    rev: int = Field(ge=0)  # Stand, auf dem die Änderung beruht


@router.put("/api/projects/{project_id}/books/{book}/cover")
def save_cover(project_id: Id, book: Key, body: Cover, account: Account):
    # Nur was vom Standard abweicht, damit ein unverändertes Deckblatt auch als unverändert gilt
    settings = body.settings.model_dump(exclude_defaults=True)
    with db.write() as c:
        return books.save_cover(c, account, project_id, book, settings, body.rev)


@router.post("/api/projects/{project_id}/books/{book}/images")
def add_image(project_id: Id, book: Key, account: Account, file: UploadFile = File(...)):
    data = file.file.read(books.MAX_IMAGE + 1)
    if len(data) > books.MAX_IMAGE:
        raise HTTPException(413, f"Bilder dürfen höchstens {books.MAX_IMAGE // 1024 // 1024} MB groß sein.")
    if not books.image_type(data):
        raise HTTPException(400, "Möglich sind PNG, JPG, WebP und SVG.")
    if books.image_type(data) == figures.SVG and not (data := figures.clean_svg(data)):
        raise HTTPException(400, "Diese SVG-Datei lässt sich nicht lesen.")
    with db.write() as c:
        books.require(c, account, project_id, book, books.EDIT)
        books.project_row(c, project_id)
        return {"id": books.add_image(c, project_id, book, data)}


@router.get("/api/projects/{project_id}/books/{book}/images/{image}")
def get_image(project_id: Id, book: Key, image: Id, account: Account):
    with db.read() as c:
        data, kind = books.image(c, account, project_id, book, image)
    return Response(data, media_type=kind, headers={
        "Cache-Control": "private, max-age=86400",   # der Inhalt zu einer id ändert sich nie
        "Content-Security-Policy": "default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src data:; sandbox"})   # direkt geöffnet darf ein SVG nichts
