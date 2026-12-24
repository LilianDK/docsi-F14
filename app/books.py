"""Bücher eines Projekts zusammensetzen und Rechte prüfen. Jeder Zugriff auf Inhalte geht durch require().

Rechte gelten je Konto, Projekt und Buch:
  1 = nur Releases lesen, 2 = auch die Working Version lesen und kommentieren, 3 = auch bearbeiten und Releases erstellen.
Administratoren haben überall 3.
"""
import json

import book_template
import changes
import database as db
import inventory

RELEASES, COMMENT, EDIT = 1, 2, 3


class NotFound(Exception):
    """Gibt es nicht, oder dieses Konto darf es nicht wissen."""


class Conflict(Exception):
    def __init__(self, text: str, current: dict | None = None):
        super().__init__(text)
        self.current = current


def audiences(c) -> list[dict]:
    rows = c.execute("SELECT id, name, description, position FROM audiences WHERE removed = 0 ORDER BY position, id")
    return [dict(r) for r in rows]


def templates(c) -> dict[str, dict]:
    return {b["id"]: b for b in [book_template.core(), *map(book_template.user_book, audiences(c))]}


def levels(c, account: dict, project: str) -> dict[str, int]:
    """Buch -> Recht. Für Administratoren jedes Buch, auch das eines entfernten Users."""
    if account["admin"]:
        ids = {book_template.CORE_ID, *(r["id"] for r in c.execute("SELECT id FROM audiences"))}
        return dict.fromkeys(ids, EDIT)
    rows = c.execute("SELECT book, level FROM access WHERE project = ? AND account = ? AND level > 0", (project, account["id"]))
    return {r["book"]: r["level"] for r in rows}


def require(c, account: dict, project: str, book: str, level: int) -> None:
    if levels(c, account, project).get(book, 0) < level:
        raise NotFound("Nicht gefunden, oder Sie haben dafür keine Rechte.")


def project_row(c, project: str) -> dict:
    row = c.execute("SELECT * FROM projects WHERE id = ?", (project,)).fetchone()
    if not row:
        raise NotFound("Projekt nicht gefunden.")
    return dict(row)


def list_projects(c, account: dict) -> list[dict]:
    where = "" if account["admin"] else "WHERE id IN (SELECT project FROM access WHERE account = ? AND level > 0)"
    rows = c.execute(f"SELECT id, name, created FROM projects {where} ORDER BY created DESC", () if account["admin"] else (account["id"],))
    return [dict(r) for r in rows]


def book_of_topic(c, topic: str) -> str:
    for book in templates(c).values():
        for chapter in book["chapters"]:
            if topic == chapter["id"] or any(topic == s["id"] for s in chapter.get("sections", [])):
                return book["id"]
    raise NotFound("Diesen Abschnitt gibt es nicht.")


def working(c, project: str, book_id: str) -> dict:
    """Working Version: Aufbau aus der Vorlage, Überschriften und Texte aus der Datenbank."""
    book = templates(c).get(book_id)
    if not book:
        raise NotFound("Dieses Buch gibt es nicht.")
    saved = {r["id"]: r for r in c.execute("SELECT id, title, text FROM topics WHERE project = ?", (project,))}

    def fill(topic: dict) -> dict:
        row = saved.get(topic["id"])
        return {"id": topic["id"], "type": topic["type"], "title": (row and row["title"]) or topic["title"], "text": row["text"] if row else "",
                **({"sections": [fill(s) for s in topic["sections"]]} if topic.get("sections") else {})}
    return {"title": book["title"], "color": book["color"], "icon": book["icon"], "audience": book["audience"],
            "chapters": [fill(t) for t in book["chapters"]]}


def _content(book: dict) -> str:
    """Was ein Release festhält. Die Beschreibung des Users bleibt draußen, sie ist nur für den Prompt."""
    return db.dumps({k: v for k, v in book.items() if k != "audience"})


def save_topic(c, account: dict, project: str, topic: str, title: str, text: str, rev: int) -> dict:
    require(c, account, project, book_of_topic(c, topic), EDIT)
    row = c.execute("SELECT * FROM topics WHERE project = ? AND id = ?", (project, topic)).fetchone()
    if (row["rev"] if row else 0) != rev:
        raise Conflict("Jemand anderes hat diesen Abschnitt inzwischen geändert.", _edit(row) if row else None)
    values = (title.strip(), text, account["id"], db.now(), rev + 1)
    c.execute("INSERT OR REPLACE INTO topics (project, id, title, text, who, at, rev) VALUES (?, ?, ?, ?, ?, ?, ?)", (project, topic, *values))
    return dict(zip(("title", "text", "who", "at", "rev"), values))


def _edit(row) -> dict:
    return {k: row[k] for k in ("title", "text", "who", "at", "rev")}


def freeze(c, account: dict, project: str, book: str, note: str) -> dict:
    require(c, account, project, book, EDIT)
    now = working(c, project, book)
    last = c.execute("SELECT * FROM releases WHERE project = ? AND book = ? ORDER BY n DESC LIMIT 1", (project, book)).fetchone()
    content = _content(now)
    if last and last["content"] == content:
        raise Conflict("Seit dem letzten Release hat sich nichts geändert.")
    delta = None
    if last:
        delta = {"from": {"id": last["id"], "n": last["n"], "at": last["at"]}, **changes.compare(json.loads(last["content"]), json.loads(content))}
        delta["summary"] = changes.summary(delta["list"])
    release = {"id": db.new_id(), "n": last["n"] + 1 if last else 1}
    c.execute("INSERT INTO releases (id, project, book, n, at, note, who, content, changes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
              (release["id"], project, book, release["n"], db.now(), note, account["id"], content, db.dumps(delta)))
    return release


def release(c, account: dict, project: str, release_id: str) -> dict:
    row = c.execute("SELECT * FROM releases WHERE project = ? AND id = ?", (project, release_id)).fetchone()
    if not row:
        raise NotFound("Dieses Release gibt es nicht.")
    require(c, account, project, row["book"], RELEASES)
    return {**{k: row[k] for k in ("id", "book", "n", "at", "note", "who")}, "content": json.loads(row["content"]), "changes": json.loads(row["changes"])}


def _release_meta(row) -> dict:
    content, delta = json.loads(row["content"]), json.loads(row["changes"])
    return {**{k: row[k] for k in ("id", "book", "n", "at", "note", "who")}, **{k: content[k] for k in ("title", "color", "icon")},
            "since": delta and {"n": delta["from"]["n"], "summary": delta["summary"], "renamed": bool(delta["title"])}}


def state(c, account: dict, project_id: str) -> dict:
    """Alles, was die Oberfläche für ein Projekt braucht, und nur das, was dieses Konto sehen darf."""
    allowed = levels(c, account, project_id)
    project = project_row(c, project_id)
    if not allowed:
        raise NotFound("Projekt nicht gefunden.")
    releases = [r for r in c.execute("SELECT * FROM releases WHERE project = ? ORDER BY book, n", (project_id,)) if r["book"] in allowed]
    last = {r["book"]: r["content"] for r in releases}
    books, topics = [], set()
    for book_id, book in templates(c).items():
        if allowed.get(book_id, 0) < COMMENT:
            continue
        books.append({**book, "level": allowed[book_id], "changed": last.get(book_id) != _content(working(c, project_id, book_id))})
        topics |= {t["id"] for chapter in book["chapters"] for t in [chapter, *chapter.get("sections", [])]}
    edits = {r["id"]: _edit(r) for r in c.execute("SELECT * FROM topics WHERE project = ?", (project_id,)) if r["id"] in topics}
    comments = {r["id"]: {**{k: r[k] for k in ("topic", "parent", "text", "who", "at")}, "done": bool(r["done"]), **json.loads(r["anchor"] or "{}")}
                for r in c.execute("SELECT * FROM comments WHERE project = ?", (project_id,)) if r["topic"] in topics}
    seen = {e["who"] for e in [*edits.values(), *comments.values()]} | {r["who"] for r in releases} | {account["id"]}
    people = {r["id"]: {"name": r["name"], "animal": r["animal"]} for r in c.execute("SELECT id, name, animal FROM accounts") if r["id"] in seen}
    result = {"id": project_id, "name": project["name"], "books": books, "edits": edits, "comments": comments,
              "releases": [_release_meta(r) for r in releases], "people": people, "source": None}
    if allowed.get(book_template.CORE_ID, 0) >= COMMENT:   # Der Code gehört zur vollständigen Dokumentation
        found = json.loads(project["inventory"])
        result["source"] = {"modules": len(found["modules"]), "notes": found["notes"], "coverage": inventory.coverage(found["modules"])}
    return result
