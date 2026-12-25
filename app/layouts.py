"""Layout von One-Pager und Produktblatt. Inhalt und Aussehen sind getrennt: Die Texte stehen in den Abschnitten des Buchs,
das Layout sagt nur, welcher Baustein wo und wie steht. Gesetzt wird die Seite im Browser (static/js/layout.js).

Ein Layout gibt es nur für Zielgruppen mit eigener Gliederung (audiences.form). Ohne eigenes gilt die Vorlage aus FIRST.
Leere Farben heißen: Standard aus static/design/theme.css. In Vorlagen steht als Quelle „*kernaussage“, im Buch „<Buch>-kernaussage“.
"""
import json

import book_template
import books
import database as db

LIMIT = {"onepager": 1, "sheet": 4}   # so viele Seiten sind vorgesehen
FIRST = {"onepager": "klar", "sheet": "blatt"}
MOST = 100                             # eigene Vorlagen insgesamt
KINDS = ("title", "claim", "text", "benefits", "picture", "numbers", "quote", "facts", "contact", "logo", "qr")


def _block(name: str, kind: str, width: int, source: str = "", **more) -> dict:
    return {"id": name, "kind": kind, "source": source and f"*{source}", "width": width, **more}


TEMPLATES = {
    "klar": {"name": "Klar", "settings": {"body_size": 10.5, "footer": "{titel}, {version}", "blocks": [
        _block("logo", "logo", 6, heading=False), _block("titel", "title", 6), _block("kern", "claim", 6, "kernaussage", heading=False),
        _block("problem", "text", 3, "problem"), _block("loesung", "text", 3, "loesung"), _block("vorteile", "benefits", 6, "vorteile", tone="tint"),
        _block("bild", "picture", 3, "ansicht"), _block("eckdaten", "facts", 3, "eckdaten"),
        _block("belege", "text", 3, "belege"), _block("schritt", "text", 3, "schritt", tone="accent")]}},
    "kraeftig": {"name": "Kräftig", "settings": {"heading_font": "bedienung", "text_font": "bedienung", "title_size": 34, "gap": 6, "blocks": [
        _block("titel", "title", 6, tone="accent", align="center"), _block("kern", "claim", 6, "kernaussage", heading=False, align="center"),
        _block("vorteile", "benefits", 6, "vorteile"), _block("bild", "picture", 6, "ansicht"),
        _block("problem", "text", 2, "problem", tone="line"), _block("loesung", "text", 2, "loesung", tone="line"), _block("belege", "text", 2, "belege", tone="line"),
        _block("eckdaten", "facts", 3, "eckdaten", tone="tint"), _block("schritt", "text", 3, "schritt", tone="accent")]}},
    "blatt": {"name": "Produktblatt", "settings": {"body_size": 10, "header": "{titel}", "footer": "{version}, {datum}", "numbers": True, "blocks": [
        _block("logo", "logo", 6, heading=False), _block("titel", "title", 6), _block("kern", "claim", 6, "kernaussage", heading=False, tone="tint"),
        _block("problem", "text", 6, "problem"), _block("loesung", "text", 6, "loesung"), _block("vorteile", "benefits", 6, "vorteile"),
        _block("bild", "picture", 6, "ansicht"), _block("funktionen", "text", 6, "funktionen"), _block("belege", "text", 6, "belege"),
        _block("eckdaten", "facts", 3, "eckdaten", tone="tint"), _block("voraussetzungen", "text", 3, "voraussetzungen"),
        _block("schritt", "text", 6, "schritt", tone="accent")]}},
}


def _placed(settings: dict, book: dict) -> dict:
    """Vorlage auf ein Buch beziehen. Bausteine zu Abschnitten, die dieses Buch nicht kennt, fallen weg."""
    known = {t["id"] for t in book_template.user_book({**book["audience"], "id": book["id"], "position": 0})["chapters"]}
    blocks = [{**b, "source": f"{book['id']}-{b['source'][1:]}" if b.get("source") else ""} for b in settings.get("blocks", [])]
    return {**settings, "blocks": [b for b in blocks if not b["source"] or b["source"] in known]}


def _portable(settings: dict, book: dict) -> dict:
    """Layout als Vorlage: ohne Texte und Bilder, denn die gehören zu einem Projekt, und Vorlagen gelten für alle."""
    known = {t["id"] for t in book["chapters"]}
    blocks = [{**{k: v for k, v in b.items() if k not in ("text", "alt", "image")},
               "source": f"*{b['source'].removeprefix(book['id'] + '-')}" if b.get("source") in known else ""} for b in settings.get("blocks", [])]
    return {**{k: v for k, v in settings.items() if k not in ("header", "footer", "background", "logo")}, "blocks": blocks}


def _row(c, project: str, book: str):
    return c.execute("SELECT settings, rev FROM layouts WHERE project = ? AND book = ?", (project, book)).fetchone()


def _form(book: dict) -> str:
    return (book["audience"] or {}).get("form", "")


def of_book(c, project: str, book: dict) -> dict | None:
    """{settings, rev, limit, product} oder None, wenn das Buch nach der Norm gegliedert ist."""
    form = _form(book)
    if not form:
        return None
    row = _row(c, project, book["id"])
    settings = json.loads(row["settings"]) if row else _placed(TEMPLATES[FIRST[form]]["settings"], book)
    return {"settings": settings, "rev": row["rev"] if row else 0, "limit": LIMIT[form],
            "product": c.execute("SELECT name FROM projects WHERE id = ?", (project,)).fetchone()[0]}   # steht als Titel da, solange das Deckblatt keinen hat


def images(layout: dict | None) -> set[str]:
    """ids der eigenen Bilder in einem Layout."""
    if not layout:
        return set()
    return {i for i in (layout.get("background"), layout.get("logo"), *(b.get("image") for b in layout.get("blocks", []))) if i and i != "none"}


def _book(c, account: dict, project: str, book_id: str) -> dict:
    books.require(c, account, project, book_id, books.EDIT)
    books.project_row(c, project)
    book = books.templates(c).get(book_id)
    if not book or not _form(book):
        raise books.NotFound("Dieses Buch hat kein eigenes Layout.")
    return book


def save(c, account: dict, project: str, book_id: str, settings: dict, rev: int) -> dict:
    book = _book(c, account, project, book_id)
    now = of_book(c, project, book)
    if now["rev"] != rev:
        raise books.Conflict("Jemand anderes hat das Layout inzwischen geändert.", now)
    ids = [b["id"] for b in settings.get("blocks", [])]
    if len(ids) != len(set(ids)):
        raise books.Conflict("Jeder Baustein darf nur einmal vorkommen.")
    if len(books.pictures(c, project, book_id, images(settings))) != len(images(settings)):
        raise books.NotFound("Dieses Bild gibt es nicht.")
    c.execute("INSERT OR REPLACE INTO layouts (project, book, settings, who, at, rev) VALUES (?, ?, ?, ?, ?, ?)",
              (project, book_id, db.dumps(settings), account["id"], db.now(), rev + 1))
    return of_book(c, project, book)


def templates(c, account: dict, project: str, book_id: str) -> list[dict]:
    """[{id, name, own, settings}], auf dieses Buch bezogen. own: Dieses Konto darf sie löschen."""
    book = _book(c, account, project, book_id)
    own = c.execute("SELECT * FROM layout_templates ORDER BY LOWER(name), at").fetchall()
    return [*({"id": k, "name": t["name"], "own": False, "settings": _placed(t["settings"], book)} for k, t in TEMPLATES.items()),
            *({"id": r["id"], "name": r["name"], "own": account["admin"] or r["who"] == account["id"], "settings": _placed(json.loads(r["settings"]), book)} for r in own)]


def keep(c, account: dict, project: str, book_id: str, name: str) -> None:
    """Das Layout dieses Buchs als Vorlage für alle Projekte."""
    book = _book(c, account, project, book_id)
    if c.execute("SELECT COUNT(*) FROM layout_templates").fetchone()[0] >= MOST:
        raise books.Conflict(f"Mehr als {MOST} eigene Vorlagen sind nicht möglich.")
    c.execute("INSERT INTO layout_templates (id, name, settings, who, at) VALUES (?, ?, ?, ?, ?)",
              (db.new_id(), name, db.dumps(_portable(of_book(c, project, book)["settings"], book)), account["id"], db.now()))


def drop(c, account: dict, template: str) -> None:
    row = c.execute("SELECT who FROM layout_templates WHERE id = ?", (template,)).fetchone()
    if not row or not (account["admin"] or row["who"] == account["id"]):
        raise books.NotFound("Diese Vorlage gibt es nicht.")
    c.execute("DELETE FROM layout_templates WHERE id = ?", (template,))
