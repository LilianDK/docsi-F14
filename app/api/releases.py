"""Releases, Vergleich davor und Export als Sphinx-Projekt."""
import json
import re
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, Field, StringConstraints

import book_template
import books
import check
import database as db
import figures
import languages
import sphinx_export
from api.common import Account, Id, Key

router = APIRouter()


FileName = Annotated[str, StringConstraints(pattern=r"^[\w. -]{0,80}$")]


class Brand(BaseModel):
    """Was gerade in static/design/marke.js steht. Dateien gelten nur, wenn es sie in static/design/bilder gibt."""
    name: str = Field("docsi-F14", max_length=80)  # Name der Anwendung
    logo: FileName = ""  # Datei des Logos
    image: FileName = "einstieg.jpg"  # Datei des Bilds auf dem Deckblatt
    colors: dict[Literal["text", "accent", "tint", "paper"], Annotated[str, StringConstraints(pattern=r"^#[0-9a-f]{6}$")]] = {}   # Standardfarben für layouts.py


class NewRelease(BaseModel):
    note: str = Field("", max_length=200)  # Notiz zum Release
    stand: str | None = Field(None, pattern=r"^[0-9a-f]{32}$")  # geprüfter Inhalt, weicht er ab, wird nicht eingefroren
    brand: Brand = Brand()  # Name, Logo und Bild, die das Release festhält
    why: str = Field("", max_length=500)   # warum offene Punkte der Prüfung so bleiben


@router.post("/api/projects/{project_id}/books/{book}/releases")
def create_release(project_id: Id, book: Key, body: NewRelease, account: Account):
    with db.write() as c:
        points = check.left(c, account, project_id, book, body.why.strip())
        return books.freeze(c, account, project_id, book, body.note.strip(), body.brand.model_dump(), body.stand, points)


@router.get("/api/projects/{project_id}/books/{book}/changes")
def review_changes(project_id: Id, book: Key, account: Account):
    """Working Version gegen das letzte Release, zum Prüfen vor dem Einfrieren."""
    with db.read() as c:
        return books.review(c, account, project_id, book)


@router.get("/api/releases")
def list_releases(account: Account):
    with db.read() as c:
        return books.all_releases(c, account)


@router.get("/api/projects/{project_id}/releases/{release}")
def get_release(project_id: Id, release: Id, account: Account):
    with db.read() as c:
        return books.release(c, account, project_id, release)


@router.get("/api/projects/{project_id}/books/{book}/export")
def export(project_id: Id, book: Key, account: Account, release: str | None = None, reference: bool = False, language: Annotated[str, Query(pattern=r"^[a-z]{2}$")] = languages.MAIN):
    """Ein Buch als Sphinx-Projekt. Die Referenz aus dem Code gibt es nur zur vollständigen Dokumentation."""
    with languages.speaking(language), db.read() as c:
        content, version, frozen = books.content(c, account, project_id, book, release, language)
        project = books.project_row(c, project_id)
        pictures = books.pictures(c, project_id, book, figures.files(content))
        front = books.front(c, project_id, book, content, frozen)
        found = None
        if reference:
            books.require(c, account, project_id, book_template.CORE_ID, books.COMMENT)
            found = json.loads(project["inventory"]) if book == book_template.CORE_ID else None
        plain = f"{project['name']}-{content['title']}-{version}{'' if language == languages.MAIN else f'-{language}'}".translate(str.maketrans(dict(zip("äöüÄÖÜß", ("ae", "oe", "ue", "Ae", "Oe", "Ue", "ss")))))
        name = re.sub(r"[^A-Za-z0-9._-]+", "-", plain).strip("-.")
        data = sphinx_export.build_zip(project["name"], content, version, front, frozen and frozen["changes"], found if found and found["modules"] else None, pictures)
    return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}.zip"'})
