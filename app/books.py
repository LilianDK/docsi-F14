"""Bücher eines Projekts zusammensetzen und Rechte prüfen. Jeder Zugriff auf Inhalte geht durch require().

Rechte gelten je Konto, Projekt und Buch:
  1 = nur Releases lesen, 2 = auch die Working Version lesen und kommentieren, 3 = auch bearbeiten und Releases erstellen.
Administratoren haben überall 3.
"""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import abbreviations
import book_template
import both_ways
import changes
import concepts
import database as db
import figures
import fill
import inventory
import languages
import layouts
import links
import outline
import sbom
import tables
import tasks
import translate

RELEASES, COMMENT, EDIT = 1, 2, 3
PICTURES = Path(__file__).parent / "static" / "design" / "bilder"   # Standardbild und Logo
MAX_IMAGE = 8 * 1024 * 1024


class NotFound(Exception):
    """Gibt es nicht, oder dieses Konto darf es nicht wissen."""


class Conflict(Exception):
    def __init__(self, text: str, current: dict | None = None):
        super().__init__(text)
        self.current = current


def terms(c, project: str) -> dict[str, dict]:
    """Wortliste des Projekts: id -> {word, avoid, short, note}."""
    rows = c.execute("SELECT id, word, avoid, short, note FROM terms WHERE project = ? ORDER BY word COLLATE NOCASE, id", (project,))
    return {r["id"]: {"word": r["word"], "avoid": [a for a in r["avoid"].split("\n") if a], "short": r["short"], "note": r["note"]} for r in rows}


def vocabulary(c, project: str) -> list[dict]:
    """Wortliste und bestätigte Begriffe des Begriffsmodells, für Schreibhilfe, KI und Abkürzungen. Bei Doppeltem gilt die Wortliste."""
    known = list(terms(c, project).values())
    words, shorts = {t["word"].lower() for t in known}, {t["short"] for t in known if t["short"]}
    for row in c.execute("SELECT data FROM concepts WHERE project = ? AND sort = 'concept' AND confirmed = 1 ORDER BY id", (project,)):
        text = json.loads(row["data"])["texts"][languages.MAIN]
        if (text["avoid"] or text["short"]) and text["name"].lower() not in words:
            known.append({"word": text["name"], "avoid": text["avoid"], "short": "" if text["short"] in shorts else text["short"], "note": text["note"]})
    return known


def first_audiences() -> None:
    """Auditor und Endnutzer gibt es von Anfang an. Wer sie entfernt oder umbenennt, bekommt sie nicht zurück."""
    with db.write() as c:
        for audience_id, name, description in book_template.FIRST_AUDIENCES:
            there = {r["id"]: r["name"].strip().lower() for r in c.execute("SELECT id, name FROM audiences")}
            if audience_id in there or set(there.values()) & set(book_template.SAME_AUDIENCE.get(audience_id, ())):
                continue
            c.execute("INSERT INTO audiences (id, name, description, position) SELECT ?, ?, ?, COALESCE(MAX(position), -1) + 1 FROM audiences",
                      (audience_id, name, description))


def audiences(c) -> list[dict]:
    rows = c.execute("SELECT id, name, description, position, form FROM audiences WHERE removed = 0 ORDER BY position, id")
    return [dict(r) for r in rows]


def templates(c, project: str | None = None) -> dict[str, dict]:
    """Alle Bücher mit Kapiteln, Abschnitten und Hinweisen. Mit project gilt der eigene Aufbau dieses Projekts, ohne nur die Vorlage."""
    found = {b["id"]: b for b in [book_template.core(), *map(book_template.user_book, audiences(c))]}
    return outline.apply(c, project, found) if project else found


def levels(c, account: dict, project: str) -> dict[str, int]:
    """Buch -> Recht. Für Administratoren jedes Buch, auch das einer entfernten Zielgruppe. Im Papierkorb ist ein Projekt für alle zu."""
    if not _open(c, project):
        return {}
    if account["admin"]:
        ids = {book_template.CORE_ID, *(r["id"] for r in c.execute("SELECT id FROM audiences"))}
        return dict.fromkeys(ids, EDIT)
    rows = c.execute("SELECT book, level FROM access WHERE project = ? AND account = ? AND level > 0", (project, account["id"]))
    return {r["book"]: r["level"] for r in rows}


def require(c, account: dict, project: str, book: str, level: int) -> None:
    if levels(c, account, project).get(book, 0) < level:
        raise NotFound("Nicht gefunden, oder Sie haben dafür keine Rechte.")


def edits(c, account: dict, project: str) -> bool:
    """Bearbeitet dieses Konto mindestens ein Buch? Dann sieht und pflegt es auch die Wortliste."""
    return EDIT in levels(c, account, project).values()


def _open(c, project: str):
    return c.execute("SELECT * FROM projects WHERE id = ? AND removed IS NULL", (project,)).fetchone()


def project_row(c, project: str) -> dict:
    row = _open(c, project)
    if not row:
        raise NotFound("Projekt nicht gefunden.")
    return dict(row)


def list_projects(c, account: dict) -> list[dict]:
    where = "" if account["admin"] else "AND id IN (SELECT project FROM access WHERE account = ? AND level > 0)"
    rows = c.execute(f"SELECT id, name, created, name IN (SELECT name FROM packages) AS supplied FROM projects WHERE removed IS NULL {where} "
                     "ORDER BY supplied, CASE WHEN supplied THEN name END, created DESC", () if account["admin"] else (account["id"],))
    return [dict(r) for r in rows]


# ---------- Papierkorb ----------
TRASH_DAYS = 30


def _named(row, name: str) -> None:
    if name.strip() != row["name"].strip():
        raise Conflict("Der eingetippte Name passt nicht zum Projekt. Es wurde nichts gelöscht.")


def trash(c) -> list[dict]:
    rows = c.execute("SELECT id, name, removed, remover FROM projects WHERE removed IS NOT NULL ORDER BY removed DESC")
    people = {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM accounts")}
    return [{"id": r["id"], "name": r["name"], "removed": r["removed"], "who": people.get(r["remover"], ""), "until": (datetime.fromisoformat(r["removed"]) + timedelta(days=TRASH_DAYS)).isoformat()} for r in rows]


def remove(c, account: dict, project: str, name: str) -> None:
    """In den Papierkorb legen. Der Name schützt davor, das falsche Projekt zu treffen."""
    _named(project_row(c, project), name)
    c.execute("UPDATE projects SET removed = ?, remover = ? WHERE id = ?", (db.now(), account["id"], project))


def _removed(c, project: str):
    row = c.execute("SELECT * FROM projects WHERE id = ? AND removed IS NOT NULL", (project,)).fetchone()
    if not row:
        raise NotFound("Dieses Projekt liegt nicht im Papierkorb.")
    return row


def restore(c, project: str) -> None:
    _removed(c, project)
    c.execute("UPDATE projects SET removed = NULL, remover = NULL WHERE id = ?", (project,))


def erase(c, project: str, name: str) -> None:
    """Endgültig löschen, mit allen Texten, Kommentaren, Bildern und Releases."""
    _named(_removed(c, project), name)
    c.execute("DELETE FROM projects WHERE id = ?", (project,))


def empty_trash() -> int:
    """Was länger als TRASH_DAYS im Papierkorb liegt, endgültig löschen."""
    with db.write() as c:
        return c.execute("DELETE FROM projects WHERE removed < ?", (db.now(-TRASH_DAYS),)).rowcount


def book_of_topic(c, project: str, topic: str) -> str:
    for book in templates(c, project).values():
        for chapter in book["chapters"]:
            if topic == chapter["id"] or any(topic == s["id"] for s in chapter.get("sections", [])):
                return book["id"]
    raise NotFound("Diesen Abschnitt gibt es nicht.")


def complete(c, project: str, book_id: str) -> dict:
    """Working Version mit den Tabellen, die docsi selbst füllt. So kommt sie ins Release, in den Export und zu „Buch fragen“."""
    return sbom.fill(c, project, book_id, working(c, project, book_id))


def working(c, project: str, book_id: str) -> dict:
    """Working Version: Aufbau aus der Vorlage, Überschriften und Texte aus der Datenbank."""
    book = templates(c, project).get(book_id)
    if not book:
        raise NotFound("Dieses Buch gibt es nicht.")
    saved = {r["id"]: r for r in c.execute("SELECT id, title, text, tables FROM topics WHERE project = ?", (project,))}

    def fill(topic: dict) -> dict:
        row = saved.get(topic["id"])
        own = json.loads(row["tables"]) if row else []
        return {"id": topic["id"], "type": topic["type"], "title": (row and row["title"]) or topic["title"], "text": row["text"] if row else "",
                **({"tables": own} if own else {}), **({"sections": [fill(s) for s in topic["sections"]]} if topic.get("sections") else {})}
    result = {"title": book["title"], "audience": book["audience"], "cover": cover(c, project, book_id)["settings"],
              "chapters": [fill(t) for t in book["chapters"]]}
    if look := layouts.of_book(c, project, book):
        result["layout"] = {**look["settings"], "limit": look["limit"], "product": look["product"]}
    return {**result, "abbr": abbreviations.of_book(result, vocabulary(c, project)), "concepts": concepts.of_book(c, project, book_id, result)}


FROZEN = ("id", "type", "title", "text", "tables")   # Felder eines Abschnitts, die in ein Release dürfen


def _frozen(topic: dict) -> dict:
    return {**{k: topic[k] for k in FROZEN if k in topic}, **({"sections": [_frozen(t) for t in topic["sections"]]} if "sections" in topic else {})}


def _content(book: dict) -> str:
    return db.dumps(frozen(book))


def frozen(book: dict) -> dict:
    """Was ein Release festhält: nur, was hier aufgezählt ist. Beschreibung der Zielgruppe, Kommentare und interne Verweise bleiben draußen."""
    return {**{k: book[k] for k in ("title", "cover", "layout") if k in book}, "chapters": [_frozen(t) for t in book["chapters"]],
                     **({"abbr": [{k: a[k] for k in ("short", "long", "note")} for a in book["abbr"]]} if book.get("abbr") else {}),
                     **({"concepts": book["concepts"]} if book.get("concepts") else {}), **({"sbom": book["sbom"]} if book.get("sbom") else {})}




def save_topic(c, account: dict, project: str, topic: str, title: str, text: str, own: list[dict], rev: int) -> dict:
    require(c, account, project, book_of_topic(c, project, topic), EDIT)
    row = c.execute("SELECT * FROM topics WHERE project = ? AND id = ?", (project, topic)).fetchone()
    if (row["rev"] if row else 0) != rev:
        raise Conflict("Jemand anderes hat diesen Abschnitt inzwischen geändert.", _edit(row) if row else None)
    if topic.startswith(f"{book_template.CORE_ID}-") or book_of_topic(c, project, topic) == book_template.CORE_ID:
        tasks.remember(c, project, topic, row)
    c.execute("INSERT OR REPLACE INTO topics (project, id, title, text, tables, who, at, rev) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
              (project, topic, title.strip(), text, db.dumps(tables.norm_all(own)), account["id"], db.now(), rev + 1))
    return _edit(c.execute("SELECT * FROM topics WHERE project = ? AND id = ?", (project, topic)).fetchone())


def _edit(row) -> dict:
    return {**{k: row[k] for k in ("title", "text", "who", "at", "rev")}, "tables": json.loads(row["tables"])}


# ---------- Deckblatt und Bilder ----------
def cover(c, project: str, book: str) -> dict:
    """{settings, rev}. image und logo: fehlt = Standard aus static/design, "none" = ohne, sonst id eines Bilds."""
    row = c.execute("SELECT settings, rev FROM covers WHERE project = ? AND book = ?", (project, book)).fetchone()
    return {"settings": json.loads(row["settings"]), "rev": row["rev"]} if row else {"settings": {}, "rev": 0}


def save_cover(c, account: dict, project: str, book: str, settings: dict, rev: int) -> dict:
    require(c, account, project, book, EDIT)
    project_row(c, project)
    now = cover(c, project, book)
    if now["rev"] != rev:
        raise Conflict("Jemand anderes hat das Deckblatt inzwischen geändert.", now)
    for key in ("image", "logo"):
        if settings.get(key, "none") != "none":
            if _image(c, project, book, settings[key])["type"] == figures.SVG:
                raise NotFound("Auf dem Deckblatt sind PNG, JPG und WebP möglich.")
    c.execute("INSERT OR REPLACE INTO covers (project, book, settings, who, at, rev) VALUES (?, ?, ?, ?, ?, ?)",
              (project, book, db.dumps(settings), account["id"], db.now(), rev + 1))
    return {"settings": settings, "rev": rev + 1}


def image_type(data: bytes) -> str | None:
    """Am Inhalt erkannt, nicht am Namen."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if figures.is_svg(data):
        return figures.SVG
    return "image/webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else None


def add_image(c, project: str, book: str, data: bytes, released: bool = False) -> str:
    """Gleiche Bilder werden je Buch nur einmal gespeichert."""
    image_id = hashlib.sha256(data).hexdigest()[:32]
    c.execute("INSERT INTO images (project, book, id, type, data, released) VALUES (?, ?, ?, ?, ?, ?) "
              "ON CONFLICT DO UPDATE SET released = MAX(released, excluded.released)", (project, book, image_id, image_type(data), data, int(released)))
    return image_id


def _image(c, project: str, book: str, image_id: str):
    row = c.execute("SELECT type, data, released FROM images WHERE project = ? AND book = ? AND id = ?", (project, book, image_id)).fetchone()
    if not row:
        raise NotFound("Dieses Bild gibt es nicht.")
    return row


def image(c, account: dict, project: str, book: str, image_id: str) -> tuple[bytes, str]:
    """Bilder aus Releases sieht, wer Releases lesen darf, andere nur, wer die Working Version sieht."""
    require(c, account, project, book, RELEASES)
    row = _image(c, project, book, image_id)
    if not row["released"]:
        require(c, account, project, book, COMMENT)
    return row["data"], row["type"]


def pictures(c, project: str, book: str, ids: set[str]) -> dict[str, tuple[bytes, str]]:
    """Bilder aus dem Text für den Export. Was es nicht mehr gibt, fehlt darin."""
    rows = (c.execute("SELECT id, type, data FROM images WHERE project = ? AND book = ? AND id = ?", (project, book, i)).fetchone() for i in ids)
    return {r["id"]: (r["data"], r["type"]) for r in rows if r}


def standard_picture(name: str) -> bytes | None:
    """Bild aus static/design/bilder, falls es sich einfrieren lässt."""
    path = PICTURES / name
    if not name or Path(name).name != name or not path.is_file():
        return None
    data = path.read_bytes()
    return data if len(data) <= MAX_IMAGE and image_type(data) else None


def _freeze_look(c, project: str, book_id: str, book: dict, brand: dict) -> dict:
    """Hält fest, was sonst aus static/design käme. So sieht ein altes Release auch nach einem neuen Logo aus wie damals."""
    for image_id in figures.files(book):
        c.execute("UPDATE images SET released = 1 WHERE project = ? AND book = ? AND id = ?", (project, book_id, image_id))
    for image_id in layouts.images(book.get("layout")):
        c.execute("UPDATE images SET released = 1 WHERE project = ? AND book = ? AND id = ?", (project, book_id, image_id))
    look = {"brand": brand["name"], "audience": book["audience"]["name"] if book["audience"] else ""}
    if book.get("layout"):
        look["colors"] = brand.get("colors", {})   # die Standardfarben aus theme.css, wie sie heute sind
    for key in ("image", "logo"):
        chosen = book["cover"].get(key, "")
        if chosen not in ("", "none"):
            c.execute("UPDATE images SET released = 1 WHERE project = ? AND book = ? AND id = ?", (project, book_id, chosen))
        data = None if chosen else standard_picture(brand[key])
        if data:
            look[key] = add_image(c, project, book_id, data, released=True)
    return look


def _translated(c, project: str, book: str, now: dict) -> dict[str, dict]:
    """{Sprache: {content, audience, total, done, checked}}. Kommt mit ins Release."""
    return {code: {"content": frozen(t["book"]), "audience": (t["book"]["audience"] or {}).get("name", ""), **{k: t[k] for k in ("total", "done", "checked")}}
            for code, t in translate.of_book(c, project, book, now).items()}


def _texts(translations: dict[str, dict]) -> str:
    """Wortlaut der Übersetzungen, zum Vergleichen."""
    return db.dumps({code: [t["content"], t["audience"], t["checked"]] for code, t in translations.items()})


def _changes_in(translations: dict[str, dict], last, delta: dict | None) -> dict[str, dict]:
    """Die Änderungen je Sprache. Gab es die Sprache im letzten Release noch nicht, stehen nur die Überschriften da, denn der alte Wortlaut fehlt."""
    before, result = json.loads(last["translations"]) if last else {}, {}
    for code, t in translations.items():
        found = None
        if delta and code in before:
            found = {"from": delta["from"], **changes.compare(before[code]["content"], t["content"])}
            found["summary"] = changes.summary(found["list"])
        elif delta:
            names = {x["id"]: x["title"] for x in links.flat(t["content"])}
            found = {**delta, "title": None, "list": [{**e, "title": names.get(e["id"], e["title"]), "lines": [], "was": e["was"] and {**e["was"], "title": names.get(e["id"], e["was"]["title"])},
                                                        "kinds": [k for k in e["kinds"] if k != "umbenannt"] or ["geaendert"]} for e in delta["list"]]}
        result[code] = {**t, "changes": found}
    return result


def _since_last(c, project: str, book: str, now: dict):
    """(letztes Release, Inhalt der Working Version, Änderungen, Übersetzungen). Ohne Release oder ohne Änderung sind die Änderungen None."""
    last = c.execute("SELECT * FROM releases WHERE project = ? AND book = ? ORDER BY n DESC LIMIT 1", (project, book)).fetchone()
    content, translations = _content(now), _translated(c, project, book, now)
    if not last or last["content"] == content and _texts(json.loads(last["translations"])) == _texts(translations):
        return last, content, None, translations
    delta = {"from": {"id": last["id"], "n": last["n"], "at": last["at"]}, **changes.compare(json.loads(last["content"]), json.loads(content))}
    return last, content, {**delta, "summary": changes.summary(delta["list"])}, translations


def _stand(content: str, translations: dict[str, dict]) -> str:
    return hashlib.sha256((content + (_texts(translations) if translations else "")).encode()).hexdigest()[:32]


def review(c, account: dict, project: str, book: str) -> dict:
    """Was das nächste Release ändern würde. stand bezeichnet genau den geprüften Inhalt, freeze() vergleicht damit."""
    require(c, account, project, book, COMMENT)
    project_row(c, project)
    last, content, delta, translations = _since_last(c, project, book, complete(c, project, book))
    return {"stand": _stand(content, translations), "same": bool(last) and delta is None, "changes": delta}


def freeze(c, account: dict, project: str, book: str, note: str, brand: dict, stand: str | None = None, points: list[dict] = ()) -> dict:
    """brand: Name, Logo und Bild aus static/design/marke.js, wie die Oberfläche sie zeigt. stand: der geprüfte Inhalt aus review().
    points: was bei der Prüfung offen blieb, aus check.left()."""
    require(c, account, project, book, EDIT)
    project_row(c, project)
    now = complete(c, project, book)
    last, content, delta, translations = _since_last(c, project, book, now)
    if stand and stand != _stand(content, translations):
        raise Conflict("Das Buch hat sich inzwischen geändert. Bitte den Vergleich noch einmal ansehen.")
    if last and not delta:
        raise Conflict("Seit dem letzten Release hat sich nichts geändert.")
    release = {"id": db.new_id(), "n": last["n"] + 1 if last else 1}
    c.execute("INSERT INTO releases (id, project, book, n, at, note, who, content, look, changes, points, translations) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
              (release["id"], project, book, release["n"], db.now(), note, account["id"], content,
               db.dumps(_freeze_look(c, project, book, now, brand)), db.dumps(delta), db.dumps(list(points)), db.dumps(_changes_in(translations, last, delta))))
    return release


def release(c, account: dict, project: str, release_id: str) -> dict:
    row = c.execute("SELECT * FROM releases WHERE project = ? AND id = ?", (project, release_id)).fetchone()
    if not row:
        raise NotFound("Dieses Release gibt es nicht.")
    require(c, account, project, row["book"], RELEASES)
    # Offene Punkte der Prüfung sind intern: Sie sieht nur, wer auch die Working Version lesen darf
    points = json.loads(row["points"]) if levels(c, account, project).get(row["book"], 0) >= COMMENT else []
    return {**{k: row[k] for k in ("id", "book", "n", "at", "note", "who")}, **{k: json.loads(row[k]) for k in ("content", "look", "changes", "translations")}, "points": points}


def front(c, project: str, book_id: str, content: dict, found: dict | None) -> dict:
    """Deckblatt für den Export: {title, subtitle, text, rows, picture}. found ist das Release, None = Working Version."""
    chosen, look = content["cover"], found["look"] if found else {}
    hide, image_id = chosen.get("hide", {}), chosen.get("image") or look.get("image")
    picture = None if image_id == "none" else _image(c, project, book_id, image_id)["data"] if image_id else standard_picture("einstieg.jpg")
    audience = look["audience"] if found else (content["audience"] or {}).get("name", "")
    stand = f"Release {found['n']}, {'.'.join(reversed(found['at'][:10].split('-'))) if languages.current() == languages.MAIN else found['at'][:10]}" if found else "Working Version"
    say = languages.say
    rows = [(say("Stand"), "" if hide.get("release") else stand), (say("Zielgruppe"), "" if hide.get("audience") else audience),
            (say("Organisation"), chosen.get("org", "")), (say("Ansprechpartner"), chosen.get("contact", "")), (say("Vertraulichkeit"), chosen.get("level", ""))]
    return {"title": chosen.get("title", "").strip() or content["title"], "subtitle": chosen.get("subtitle", "").strip(),
            "text": chosen.get("text", "").strip(), "rows": [(k, v.strip()) for k, v in rows if v.strip()], "picture": picture}


def _release_meta(row, book: dict | None) -> dict:
    delta = json.loads(row["changes"])
    return {**{k: row[k] for k in ("id", "book", "n", "at", "note", "who")}, "title": json.loads(row["content"])["title"],
            "languages": {code: {k: t[k] for k in ("total", "done", "checked")} for code, t in json.loads(row["translations"]).items()},
            "color": book["color"] if book else "other", "icon": book["icon"] if book else "user",
            "since": delta and {"n": delta["from"]["n"], "summary": delta["summary"], "other": bool(delta["title"] or delta["cover"] or delta.get("abbr") or delta.get("concepts"))}}


def all_releases(c, account: dict) -> list[dict]:
    """Releases aller Projekte, die dieses Konto lesen darf, neueste zuerst. latest: das neueste seines Buchs."""
    found, known = [], templates(c)
    for project in list_projects(c, account):
        allowed = levels(c, account, project["id"])
        rows = c.execute("SELECT id, book, n, at, note, who, json_extract(content, '$.title') AS title FROM releases WHERE project = ? ORDER BY n DESC", (project["id"],))
        seen: set[str] = set()
        for r in rows:
            if r["book"] not in allowed:
                continue
            book = known.get(r["book"])
            found.append({**dict(r), "project": {"id": project["id"], "name": project["name"]}, "color": book["color"] if book else "other", "icon": book["icon"] if book else "user", "latest": r["book"] not in seen})
            seen.add(r["book"])
    return sorted(found, key=lambda r: r["at"], reverse=True)


def state(c, account: dict, project_id: str) -> dict:
    """Alles, was die Oberfläche für ein Projekt braucht, und nur das, was dieses Konto sehen darf."""
    allowed = levels(c, account, project_id)
    project = project_row(c, project_id)
    if not allowed:
        raise NotFound("Projekt nicht gefunden.")
    releases = [r for r in c.execute("SELECT * FROM releases WHERE project = ? ORDER BY book, n", (project_id,)) if r["book"] in allowed]
    last = {r["book"]: (r["content"], _texts(json.loads(r["translations"]))) for r in releases}
    books, topics, known, first, parts = [], set(), templates(c, project_id), templates(c), sbom.about(c, project_id)
    for book_id, book in known.items():
        if allowed.get(book_id, 0) < COMMENT:
            continue
        now = complete(c, project_id, book_id)
        books.append({**book, "level": allowed[book_id], "cover": cover(c, project_id, book_id), "layout": layouts.of_book(c, project_id, book), "abbr": now["abbr"], "sbom": parts if now.get("sbom") else None, "changed": last.get(book_id) != (_content(now), _texts(_translated(c, project_id, book_id, now))),
                      "languages": translate.about(c, project_id, book_id, now),
                      **({"outline": outline.about(c, project_id, first[book_id])} if allowed[book_id] >= EDIT else {})})
        topics |= {t["id"] for chapter in book["chapters"] for t in [chapter, *chapter.get("sections", [])]}
    edits = {r["id"]: _edit(r) for r in c.execute("SELECT * FROM topics WHERE project = ?", (project_id,)) if r["id"] in topics}
    said = both_ways.of_comments(c, project_id)
    comments = {r["id"]: {**{k: r[k] for k in ("topic", "parent", "text", "who", "at")}, "done": bool(r["done"]), **said.get(r["id"], {}), **json.loads(r["anchor"] or "{}")}
                for r in c.execute("SELECT * FROM comments WHERE project = ?", (project_id,)) if r["topic"] in topics}
    seen = {e["who"] for e in [*edits.values(), *comments.values()]} | {r["who"] for r in releases} | {account["id"]}
    people = {r["id"]: {"name": r["name"], "animal": r["animal"]} for r in c.execute("SELECT id, name, animal FROM accounts") if r["id"] in seen}
    core = {t["id"]: {"nr": t["nr"], "title": edits[t["id"]]["title"] or t["title"] if t["id"] in edits else t["title"]} for t in links.flat(known[book_template.CORE_ID])}
    result = {"id": project_id, "name": project["name"], "drafts": fill.drafts(c, project_id, allowed, core), "tasks": tasks.counts(c, project_id, allowed), "books": books, "edits": edits, "comments": comments,
              "releases": [_release_meta(r, known.get(r["book"])) for r in releases], "people": people, "source": None,
              "terms": terms(c, project_id) if EDIT in allowed.values() else None}
    if allowed.get(book_template.CORE_ID, 0) >= COMMENT:   # Der Code gehört zur vollständigen Dokumentation
        found = json.loads(project["inventory"])
        result["source"] = {"modules": len(found["modules"]), "notes": found["notes"], "coverage": inventory.coverage(found["modules"])}
        if allowed[book_template.CORE_ID] >= EDIT:
            result["source"]["sheets"] = c.execute("SELECT EXISTS (SELECT 1 FROM sheets WHERE project = ?1) OR EXISTS (SELECT 1 FROM repos WHERE project = ?1)", (project_id,)).fetchone()[0] == 1
    return result


def content(c, account: dict, project_id: str, book: str, release_id: str | None, language: str = languages.MAIN) -> tuple[dict, str, dict | None]:
    """Inhalt genau eines Buchs, nach Prüfung der Rechte: (Buch, Fassung, Release). In einer anderen Sprache nur, wenn es sie gibt."""
    if release_id:
        found = release(c, account, project_id, release_id)
        if found["book"] != book:
            raise NotFound("Das Release gehört zu einem anderen Buch.")
        if language != languages.MAIN:
            there = found["translations"].get(language)
            if not there:
                raise NotFound("Dieses Release gibt es nicht in dieser Sprache.")
            found = {**found, "content": there["content"], "changes": there["changes"], "look": {**found["look"], "audience": there["audience"]}}
        return found["content"], f"Release {found['n']}", found
    require(c, account, project_id, book, COMMENT)
    project_row(c, project_id)
    now = complete(c, project_id, book)
    if language != languages.MAIN:
        there = translate.of_book(c, project_id, book, now).get(language)
        if not there:
            raise NotFound("Diese Übersetzung gibt es noch nicht.")
        now = there["book"]
    return now, "Working Version", None
