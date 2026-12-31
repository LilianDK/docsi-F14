"""Ein Projekt als Ordner oder ZIP: sichern, in einer anderen docsi einlesen, mit docsi mitliefern.

Aufbau: projekt.json (Name, Bücher, Überschriften, Tabellen, Wortliste), texte/<Abschnitt>.md und bilder/<Buch>/<id>.<Endung>.
Nicht enthalten sind Konten, Rechte, Kommentare, Releases, eingelesener Code, Zugänge zu Repositorys, Aufgaben sowie Übersetzungen mit ihrer Herkunft.

Mitgelieferte Projekte liegen in app/projekte. Jedes wird genau einmal angelegt (Tabelle packages). Gibt es schon ein Projekt mit dem Namen,
passiert nichts. Ein Update ändert deshalb nie vorhandene Projekte, und ein gelöschtes kommt nicht zurück.
"""
import io
import json
import logging
import re
import zipfile
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

import book_template
import books
import database as db
import figures
import inventory
import layouts
import links
import outline
import tables

FOLDER = Path(__file__).parent / "projekte"
MOST = 200 * 1024 * 1024   # entpackt
FILES = 5000
NOTE = "Mitgelieferte Dokumentation"
SYSTEM = {"id": "", "admin": True}
_KEY = r"^[a-z0-9-]{1,80}$"
_NAME = re.compile(r"projekt\.json|texte/[a-z0-9-]{1,80}\.md|bilder/[a-z0-9-]{1,80}/[0-9a-f]{32}\.(png|jpg|webp|svg)")


class PackageError(ValueError):
    pass


class Audience(BaseModel):
    name: str = Field(max_length=60)  # Name der Zielgruppe
    description: str = Field("", max_length=2000)  # wer die Zielgruppe ist und was sie braucht
    form: str = Field("", pattern="^(|onepager|sheet)$")  # Gliederung: nach der Norm, One-Pager oder Produktblatt


class Outline(BaseModel):
    tree: list[dict] = Field(max_length=outline.MOST)  # Kapitel und Abschnitte in ihrer Reihenfolge
    own: dict[str, dict] = {}  # selbst angelegte Abschnitte nach Kennung


class Part(BaseModel):
    audience: Audience | None = None  # Zielgruppe des Buchs, None = Buch der Vorlage
    cover: dict = {}  # Angaben auf dem Deckblatt
    outline: Outline | None = None  # eigener Aufbau, None = wie in der Vorlage
    layout: dict | None = None  # Layout von One-Pager oder Produktblatt


class Topic(BaseModel):
    title: str = Field("", max_length=120)  # eigene Überschrift, leer = wie in der Vorlage
    tables: list[dict] = Field([], max_length=50)  # Tabellen des Abschnitts, siehe tables.py


class Term(BaseModel):
    word: str = Field(min_length=1, max_length=80)  # Wort, das gilt
    avoid: list[str] = Field([], max_length=20)  # Wörter, die man dafür nicht schreiben soll
    short: str = Field("", max_length=40)  # Kurzform fürs Abkürzungsverzeichnis
    note: str = Field("", max_length=1000)  # Erklärung des Worts


class Package(BaseModel):
    model_config = ConfigDict(extra="ignore")
    format: int = Field(ge=1, le=1)  # Version des Dateiformats
    name: str = Field(min_length=1, max_length=60)  # Name des Projekts
    books: dict[str, Part]  # Bücher nach Kennung
    topics: dict[str, Topic] = Field(max_length=2000)  # Überschriften und Tabellen der Abschnitte nach Kennung
    terms: list[Term] = Field([], max_length=2000)  # Wortliste des Projekts


# ---------- Sichern ----------
def export(c, project: str) -> dict[str, bytes]:
    """{Pfad: Inhalt}. Bücher ohne eigenen Inhalt bleiben weg."""
    row = books.project_row(c, project)
    saved = {r["id"]: r for r in c.execute("SELECT id, title, text, tables FROM topics WHERE project = ?", (project,))}
    found, topics, files = {}, {}, {}
    for book_id, book in books.templates(c, project).items():
        own = c.execute("SELECT tree, own FROM outlines WHERE project = ? AND book = ?", (project, book_id)).fetchone()
        cover = books.cover(c, project, book_id)["settings"]
        look = c.execute("SELECT settings FROM layouts WHERE project = ? AND book = ?", (project, book_id)).fetchone()
        mine = {t["id"]: saved[t["id"]] for t in links.flat(book) if t["id"] in saved}
        if not (own or cover or look or any(r["text"].strip() or r["tables"] != "[]" or r["title"] for r in mine.values())):
            continue
        layout = json.loads(look["settings"]) if look else None
        found[book_id] = {"audience": book["audience"], "cover": cover, "layout": layout,
                          "outline": {"tree": json.loads(own["tree"]), "own": json.loads(own["own"])} if own else None}
        for topic, r in sorted(mine.items()):
            topics[topic] = {"title": r["title"], "tables": json.loads(r["tables"])}
            files[f"texte/{topic}.md"] = (r["text"].rstrip() + "\n").encode()
        wanted = figures.files(books.working(c, project, book_id)) | layouts.images(layout) | {i for i in (cover.get("image"), cover.get("logo")) if i and i != "none"}
        for image, (data, kind) in books.pictures(c, project, book_id, wanted).items():
            files[f"bilder/{book_id}/{image}.{figures.SUFFIX[kind]}"] = data
    terms = [{"word": r["word"], "avoid": json.loads(r["avoid"]), "short": r["short"], "note": r["note"]}
             for r in c.execute("SELECT word, avoid, short, note FROM terms WHERE project = ? ORDER BY LOWER(word), id", (project,))]
    head = {"format": 1, "name": row["name"], "books": found, "topics": topics, "terms": terms}
    return {"projekt.json": (json.dumps(head, ensure_ascii=False, indent=1) + "\n").encode(), **files}


def as_zip(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


# ---------- Einlesen ----------
def wanted(name: str) -> bool:
    return bool(_NAME.fullmatch(name))


def _audience(c, book: str, audience: Audience | None) -> str:
    """id der Zielgruppe hier: dieselbe, eine mit gleichem Namen und gleicher Gliederung, sonst neu angelegt."""
    if book == book_template.CORE_ID:
        return book
    if not audience:
        raise PackageError("In dieser Datei fehlt die Zielgruppe zu einem Buch.")
    there = {r["id"]: r for r in c.execute("SELECT id, name, form, removed FROM audiences ORDER BY removed, position")}
    if book in there and there[book]["form"] == audience.form:
        c.execute("UPDATE audiences SET removed = 0 WHERE id = ?", (book,))
        return book
    alike = {audience.name.strip().lower(), *book_template.SAME_AUDIENCE.get(book, ())}
    for r in there.values():
        if not r["removed"] and r["form"] == audience.form and r["name"].strip().lower() in alike:
            return r["id"]
    new = book if book not in there and re.fullmatch(r"u[0-9a-f]{16}|auditor|endnutzer", book) else f"u{db.new_id()[:16]}"
    c.execute("INSERT INTO audiences (id, name, description, form, position) SELECT ?, ?, ?, ?, COALESCE(MAX(position), -1) + 1 FROM audiences",
              (new, audience.name, audience.description, audience.form))
    return new


def _read(files: dict[str, bytes]) -> Package:
    try:
        return Package.model_validate_json(files.get("projekt.json", b""))
    except ValidationError:
        raise PackageError("Das ist keine Projektdatei von docsi, oder sie ist beschädigt.") from None


def take_in(c, files: dict[str, bytes], who: str) -> str:
    """Neues Projekt aus den Dateien anlegen, liefert seine id. Vorhandene Projekte bleiben, wie sie sind."""
    from api.covers import CoverSettings   # hier, sonst laden sich die Module im Kreis
    from api.layouts import Layout
    from api.outline import Outline as Tree
    from api.writing import MAX_TEXT
    package, project, now = _read(files), db.new_id(), db.now()
    c.execute("INSERT INTO projects (id, name, created, inventory) VALUES (?, ?, ?, ?)", (project, package.name, now, db.dumps(inventory.EMPTY)))
    ids = {book: _audience(c, book, part.audience) for book, part in package.books.items()}
    if len(set(ids.values())) != len(ids):
        raise PackageError("Diese Projektdatei nennt eine Zielgruppe doppelt.")
    owner = {t: next((b for b in sorted(ids, key=len, reverse=True) if t.startswith(b + "-")), "") for t in package.topics}

    def here(key: str) -> str:
        book = owner.get(key) or next((b for b in sorted(ids, key=len, reverse=True) if key.startswith(b + "-")), "")
        return ids[book] + key[len(book):] if book else key
    moved = {book: new for book, new in ids.items() if book != new}
    target = re.compile(r"(?<=\]\(#)(" + "|".join(map(re.escape, moved)) + r")(?=-)") if moved else None
    text_here = (lambda t: target.sub(lambda m: moved[m[1]], t)) if target else (lambda t: t)   # Links im Text
    try:
        for name, data in files.items():
            if name.startswith("bilder/"):
                book, image = name.split("/")[1], Path(name).stem
                kind = books.image_type(data) if len(data) <= books.MAX_IMAGE else None
                if book not in ids or not kind or kind == figures.SVG and not (data := figures.clean_svg(data)):
                    raise PackageError("Ein Bild in dieser Datei ist zu groß oder beschädigt.")
                c.execute("INSERT INTO images (project, book, id, type, data) VALUES (?, ?, ?, ?, ?)", (project, ids[book], image, kind, data))
        for book, part in package.books.items():
            new = ids[book]
            if cover := CoverSettings(**part.cover).model_dump(exclude_defaults=True):
                c.execute("INSERT INTO covers (project, book, settings, who, at, rev) VALUES (?, ?, ?, ?, ?, 1)", (project, new, db.dumps(cover), who, now))
            if part.outline:
                node = lambda n: {"id": here(n["id"]), "type": n["type"]}   # noqa: E731
                tree = [{**node(n), "sections": [node(s) for s in n.get("sections", [])]} for n in part.outline.tree]
                Tree(tree=tree, rev=0)
                own = {k: {"type": t["type"], "title": str(t["title"])[:120], "parent": here(str(t.get("parent", "")))}
                       for k, t in part.outline.own.items() if outline.OWN.fullmatch(k) and t["type"] in outline.TYPES}
                c.execute("INSERT INTO outlines (project, book, tree, own, who, at, rev) VALUES (?, ?, ?, ?, ?, ?, 1)", (project, new, db.dumps(tree), db.dumps(own), who, now))
            if part.layout and part.audience and part.audience.form:
                look = Layout(**part.layout).model_dump(exclude_defaults=True)
                look["blocks"] = [{**b, **({"source": here(b["source"])} if b.get("source") else {})} for b in look.get("blocks", [])]
                c.execute("INSERT INTO layouts (project, book, settings, who, at, rev) VALUES (?, ?, ?, ?, ?, 1)", (project, new, db.dumps(look), who, now))
        for key, topic in package.topics.items():
            text = files.get(f"texte/{key}.md", b"").decode().rstrip()
            if not re.fullmatch(_KEY, key) or len(text) > MAX_TEXT:
                raise PackageError("Ein Abschnitt in dieser Datei ist ungültig oder zu lang.")
            c.execute("INSERT INTO topics (project, id, title, text, tables, who, at, rev) VALUES (?, ?, ?, ?, ?, ?, ?, 1)",
                      (project, here(key), topic.title.strip(), text_here(text), text_here(db.dumps(tables.norm_all(topic.tables))), who, now))
        for t in package.terms:
            c.execute("INSERT INTO terms (project, id, word, avoid, short, note) VALUES (?, ?, ?, ?, ?, ?)", (project, db.new_id(), t.word, db.dumps(t.avoid), t.short, t.note))
        for new in ids.values():
            books.working(c, project, new)   # lässt sich das Buch lesen?
    except (ValidationError, KeyError, TypeError, AttributeError, UnicodeDecodeError):
        raise PackageError("Das ist keine Projektdatei von docsi, oder sie ist beschädigt.") from None
    return project


# ---------- Mitgeliefert ----------
def _name(folder: Path) -> str:
    return json.loads((folder / "projekt.json").read_text(encoding="utf-8"))["name"]


def supply() -> None:
    """Beim Start: mitgelieferte Projekte anlegen, jedes nur einmal, und gleich Release 1 erstellen, damit man sie herunterladen kann."""
    for folder in sorted(p.parent for p in FOLDER.glob("*/projekt.json")):
        try:
            with db.write() as c:
                name = _name(folder)
                if c.execute("SELECT 1 FROM packages WHERE name = ?", (folder.name,)).fetchone():
                    continue
                c.execute("INSERT INTO packages (name, at) VALUES (?, ?)", (folder.name, db.now()))
                if c.execute("SELECT 1 FROM projects WHERE LOWER(TRIM(name)) = ?", (name.strip().lower(),)).fetchone():
                    continue
                files = {str(p.relative_to(folder)).replace("\\", "/"): p.read_bytes() for p in folder.rglob("*") if p.is_file()}
                project = take_in(c, {k: v for k, v in files.items() if wanted(k)}, SYSTEM["id"])
                for book in books.templates(c, project):
                    if any(t["text"].strip() for t in links.flat(books.working(c, project, book))):
                        books.freeze(c, SYSTEM, project, book, NOTE, {"name": "docsi-F14", "logo": "", "image": "einstieg.jpg"})
        except Exception:   # ein fehlerhaftes Projekt darf den Start nicht verhindern. Beim nächsten Start kommt der nächste Versuch
            logging.getLogger("docsi").exception("Mitgeliefertes Projekt %s nicht angelegt", folder.name)
