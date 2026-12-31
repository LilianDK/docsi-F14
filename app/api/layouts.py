"""Layout von One-Pager und Produktblatt, dazu die Vorlagen."""
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

import database as db
import layouts
from api.common import Account, Id, Key, Name
from api.covers import Picture

router = APIRouter()

Color = Annotated[str, StringConstraints(pattern=r"^(#[0-9a-f]{6})?$")]
Font = Literal["lesen", "bedienung", "roboto"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Block(Strict):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{1,20}$")]  # Kennung des Bausteins
    kind: Literal[layouts.KINDS]  # Art des Bausteins, siehe layouts.KINDS
    source: str = Field("", pattern=r"^[\w-]{0,80}$")   # Abschnitt des Buchs
    text: str = Field("", max_length=2000)               # eigener Text statt eines Abschnitts, beim QR-Code die Adresse
    width: int = Field(6, ge=1, le=12)                   # in Spalten
    height: int = Field(0, ge=0, le=400)                 # mindestens so viele Millimeter
    scale: int = Field(100, ge=60, le=200)               # Schriftgröße in Prozent
    tone: Literal["", "tint", "accent", "line"] = ""  # Farbe: ohne, zart hinterlegt, kräftig hinterlegt oder mit Linie
    align: Literal["", "center"] = ""  # Ausrichtung, leer = links
    heading: bool = True  # Überschrift zeigen
    hidden: bool = False  # Baustein ausblenden
    image: Picture = ""  # Kennung des Bilds
    alt: str = Field("", max_length=400)  # Beschreibung des Bilds für Screenreader


class Layout(Strict):
    size: Literal["A4", "A5", "LETTER"] = "A4"  # Papierformat
    landscape: bool = False  # Querformat
    top: int = Field(16, ge=5, le=60)                    # Ränder in Millimeter
    right: int = Field(16, ge=5, le=60)  # rechter Rand in Millimeter
    bottom: int = Field(18, ge=5, le=60)  # unterer Rand in Millimeter
    left: int = Field(16, ge=5, le=60)  # linker Rand in Millimeter
    columns: int = Field(6, ge=1, le=12)  # Spalten des Rasters
    gap: int = Field(5, ge=0, le=20)  # Abstand zwischen den Bausteinen in Millimeter
    text: Color = ""  # Textfarbe, leer = Standard
    accent: Color = ""  # Akzentfarbe, leer = Standard
    tint: Color = ""  # Farbe für zart hinterlegte Bausteine, leer = Standard
    paper: Color = ""  # Farbe des Papiers, leer = Standard
    heading_font: Font = "lesen"  # Schrift der Überschriften
    text_font: Font = "bedienung"  # Schrift des Texts
    body_size: float = Field(9.5, ge=6, le=16)  # Schriftgröße des Texts in Punkt
    heading_size: float = Field(12, ge=7, le=30)  # Schriftgröße der Überschriften in Punkt
    title_size: float = Field(28, ge=12, le=80)  # Schriftgröße des Titels in Punkt
    line: float = Field(1.35, ge=1, le=2)  # Zeilenabstand
    header: str = Field("", max_length=160)  # Kopfzeile, auch mit Platzhaltern wie {titel}
    footer: str = Field("", max_length=160)  # Fußzeile, auch mit Platzhaltern wie {version}
    numbers: bool = False                                # Seitenzahlen
    background: Picture = ""  # Kennung des Hintergrundbilds
    logo: Picture = ""  # Kennung des Logos
    blocks: list[Block] = Field(max_length=40)  # Bausteine in ihrer Reihenfolge


class Saved(BaseModel):
    settings: Layout  # das ganze Layout
    rev: int = Field(ge=0)  # Stand, auf dem die Änderung beruht


class Named(BaseModel):
    name: Name  # Name der Vorlage


@router.put("/api/projects/{project_id}/books/{book}/layout")
def save_layout(project_id: Id, book: Key, body: Saved, account: Account):
    with db.write() as c:
        return layouts.save(c, account, project_id, book, body.settings.model_dump(exclude_defaults=True), body.rev)


@router.get("/api/projects/{project_id}/books/{book}/layout-templates")
def list_templates(project_id: Id, book: Key, account: Account):
    with db.read() as c:
        return layouts.templates(c, account, project_id, book)


@router.post("/api/projects/{project_id}/books/{book}/layout-templates")
def keep_template(project_id: Id, book: Key, body: Named, account: Account):
    with db.write() as c:
        layouts.keep(c, account, project_id, book, body.name)
        return layouts.templates(c, account, project_id, book)


@router.delete("/api/layout-templates/{template}")
def drop_template(template: Id, account: Account):
    with db.write() as c:
        layouts.drop(c, account, template)
    return {}
